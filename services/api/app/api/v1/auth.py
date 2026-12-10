from typing import Optional
from fastapi import APIRouter, Depends, Query, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import UnauthorizedError
from app.core.security import generate_opaque_token
from app.dependencies.auth import (
    ACCESS_COOKIE_NAME,
    CSRF_COOKIE_NAME,
    REFRESH_COOKIE_NAME,
    get_current_user,
)
from app.models.identity import User
from app.schemas.auth import (
    ChangePasswordRequest,
    CompleteRegistrationRequest,
    ForgotPasswordRequest,
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    RegistrationAuthorizationResponse,
    RequestRegistrationOtpRequest,
    ResendOtpRequest,
    ResetPasswordRequest,
    TokenPairResponse,
    UserResponse,
    VerifyRegistrationOtpRequest,
)
from app.schemas.common import MessageResponse
from app.services import auth_service, oauth_service

router = APIRouter(prefix="/auth", tags=["Authentication"])


class GoogleLinkRequest(BaseModel):
    link_token: str = Field(min_length=16)
    password: str = Field(min_length=1, max_length=128)
    device_info: Optional[str] = None


def _client_ip(request: Request) -> Optional[str]:
    fwd = request.headers.get("X-Forwarded-For")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else None


def _set_auth_cookies(response: Response, access_token: str, refresh_token: str) -> None:
    settings = get_settings()
    secure = settings.ENVIRONMENT == "production"
    response.set_cookie(
        key=ACCESS_COOKIE_NAME,
        value=access_token,
        httponly=True,
        secure=secure,
        samesite="lax",
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
    )
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        httponly=True,
        secure=secure,
        samesite="lax",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path="/api/v1/auth",
    )
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=generate_opaque_token(24),
        httponly=False,
        secure=secure,
        samesite="lax",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path="/",
    )


def _clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(ACCESS_COOKIE_NAME, path="/")
    response.delete_cookie(REFRESH_COOKIE_NAME, path="/api/v1/auth")
    response.delete_cookie(CSRF_COOKIE_NAME, path="/")


@router.get("/providers")
async def auth_providers():
    settings = get_settings()
    google_configured = bool(settings.GOOGLE_OAUTH_ENABLED and settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET)
    return {
        "google_oauth_enabled": google_configured,
        "allowed_student_domains": settings.allowed_student_domains_list,
    }


@router.post("/register/request-otp", response_model=MessageResponse, status_code=status.HTTP_200_OK)
async def register_request_otp(
    payload: RequestRegistrationOtpRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    await auth_service.request_student_registration_otp(db, payload.email, ip_address=_client_ip(request))
    return MessageResponse(message="A 6-digit verification code has been sent to your email.")


@router.post("/register/resend-otp", response_model=MessageResponse)
async def register_resend_otp(
    payload: RequestRegistrationOtpRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    await auth_service.resend_otp(db, payload.email, "REGISTER_STUDENT", ip_address=_client_ip(request))
    return MessageResponse(message="If this email is eligible, a fresh verification code has been sent.")


@router.post("/register/verify-otp", response_model=RegistrationAuthorizationResponse)
async def register_verify_otp(
    payload: VerifyRegistrationOtpRequest,
    db: AsyncSession = Depends(get_db),
):
    return await auth_service.verify_student_registration_otp(db, payload.email, payload.otp)


@router.post("/register/complete", response_model=TokenPairResponse, status_code=status.HTTP_201_CREATED)
async def register_complete(
    payload: CompleteRegistrationRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    pair = await auth_service.complete_student_registration(db, payload)
    _set_auth_cookies(response, pair.access_token, pair.refresh_token)
    return pair


@router.post("/resend-otp", response_model=MessageResponse)
async def resend_otp(
    payload: ResendOtpRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    await auth_service.resend_otp(db, payload.email, payload.purpose, ip_address=_client_ip(request))
    return MessageResponse(message="If an account matches that email, an OTP has been dispatched.")


@router.post("/login", response_model=TokenPairResponse)
async def login(
    payload: LoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    pair = await auth_service.login_user(db, payload)
    _set_auth_cookies(response, pair.access_token, pair.refresh_token)
    return pair


@router.get("/google")
async def google_login_url():
    return oauth_service.create_google_authorization_url()


@router.get("/google/callback")
async def google_callback(
    response: Response,
    code: str = Query(...),
    state: str = Query(...),
    device_info: Optional[str] = Query(default="web"),
    db: AsyncSession = Depends(get_db),
):
    state_data = oauth_service.validate_oauth_state(state)
    claims = await oauth_service.exchange_google_code_and_verify(code, state_data)
    res = await oauth_service.authenticate_google_claims(db, claims, device_info=device_info)
    if res.get("status") == "LOGGED_IN" and res.get("tokens"):
        _set_auth_cookies(response, res["tokens"]["access_token"], res["tokens"]["refresh_token"])
    return res


@router.post("/google/link")
async def google_link_account(
    payload: GoogleLinkRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    res = await oauth_service.confirm_google_account_link(
        db, payload.link_token, payload.password, device_info=payload.device_info
    )
    if res.get("status") == "LOGGED_IN" and res.get("tokens"):
        _set_auth_cookies(response, res["tokens"]["access_token"], res["tokens"]["refresh_token"])
    return res


@router.post("/refresh", response_model=TokenPairResponse)
async def refresh(
    request: Request,
    response: Response,
    payload: Optional[RefreshRequest] = None,
    db: AsyncSession = Depends(get_db),
):
    raw_refresh = (payload.refresh_token if payload else None) or request.cookies.get(REFRESH_COOKIE_NAME)
    if not raw_refresh:
        raise UnauthorizedError("Refresh token missing.", code="INVALID_REFRESH_TOKEN")
    device_info = payload.device_info if payload else "web"
    pair = await auth_service.rotate_refresh_token(db, raw_refresh, device_info)
    _set_auth_cookies(response, pair.access_token, pair.refresh_token)
    return pair


@router.post("/logout", response_model=MessageResponse)
async def logout(
    request: Request,
    response: Response,
    payload: Optional[LogoutRequest] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    raw_refresh = (payload.refresh_token if payload else None) or request.cookies.get(REFRESH_COOKIE_NAME)
    await auth_service.logout_session(db, raw_refresh, current_user.id)
    _clear_auth_cookies(response)
    return MessageResponse(message="Logged out successfully.")


@router.post("/logout-all", response_model=MessageResponse)
async def logout_all(
    response: Response,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await auth_service.logout_all_devices(db, current_user.id)
    _clear_auth_cookies(response)
    return MessageResponse(message="All active sessions have been revoked.")


@router.post("/forgot-password", response_model=MessageResponse)
async def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    await auth_service.resend_otp(db, payload.email, "RESET_PASSWORD", ip_address=_client_ip(request))
    return MessageResponse(message="If an account matches that email, a password reset OTP has been sent.")


@router.post("/reset-password", response_model=MessageResponse)
async def reset_password(payload: ResetPasswordRequest, db: AsyncSession = Depends(get_db)):
    await auth_service.reset_password_with_otp(db, payload.email, payload.otp, payload.new_password)
    return MessageResponse(message="Password updated successfully. Please log in with your new password.")


@router.post("/change-password", response_model=MessageResponse)
async def change_password(
    payload: ChangePasswordRequest,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await auth_service.change_password(
        db,
        current_user,
        current_password=payload.current_password,
        new_password=payload.new_password,
    )
    _clear_auth_cookies(response)
    return MessageResponse(message="Password changed successfully. Please sign in with your new password.")


@router.get("/me", response_model=UserResponse)
async def get_me(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await auth_service.build_user_response(db, current_user)
