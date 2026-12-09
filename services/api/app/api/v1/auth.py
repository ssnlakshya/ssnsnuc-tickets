from typing import Optional
from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.dependencies.auth import get_current_user
from app.models.identity import User
from app.schemas.auth import (
    ForgotPasswordRequest,
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    RegisterRequest,
    ResendOtpRequest,
    ResetPasswordRequest,
    TokenPairResponse,
    UserResponse,
    VerifyEmailRequest,
)
from app.schemas.common import MessageResponse
from app.services import auth_service, oauth_service

router = APIRouter(prefix="/auth", tags=["Authentication"])


class GoogleLinkRequest(BaseModel):
    link_token: str = Field(min_length=16)
    password: str = Field(min_length=1, max_length=128)
    device_info: Optional[str] = None


@router.post("/register", response_model=MessageResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, db: AsyncSession = Depends(get_db)):
    await auth_service.register_student(db, payload)
    return MessageResponse(message="Registration successful. Please verify your email using the OTP sent to your inbox.")


@router.post("/verify-email", response_model=UserResponse)
@router.post("/verify-otp", response_model=UserResponse)
async def verify_email(payload: VerifyEmailRequest, db: AsyncSession = Depends(get_db)):
    user = await auth_service.verify_email_otp(db, payload.email, payload.otp)
    return await auth_service.build_user_response(db, user)


@router.post("/resend-otp", response_model=MessageResponse)
async def resend_otp(payload: ResendOtpRequest, db: AsyncSession = Depends(get_db)):
    await auth_service.resend_otp(db, payload.email, payload.purpose)
    return MessageResponse(message="If an account matches that email, an OTP has been dispatched.")


@router.post("/login", response_model=TokenPairResponse)
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_db)):
    return await auth_service.login_user(db, payload)


@router.get("/google")
async def google_login_url():
    return oauth_service.create_google_authorization_url()


@router.get("/google/callback")
async def google_callback(
    code: str = Query(...),
    state: str = Query(...),
    device_info: Optional[str] = Query(default="web"),
    db: AsyncSession = Depends(get_db),
):
    state_data = oauth_service.validate_oauth_state(state)
    claims = await oauth_service.exchange_google_code_and_verify(code, state_data)
    return await oauth_service.authenticate_google_claims(db, claims, device_info=device_info)


@router.post("/google/link")
async def google_link_account(payload: GoogleLinkRequest, db: AsyncSession = Depends(get_db)):
    return await oauth_service.confirm_google_account_link(
        db, payload.link_token, payload.password, device_info=payload.device_info
    )


@router.post("/refresh", response_model=TokenPairResponse)
async def refresh(payload: RefreshRequest, db: AsyncSession = Depends(get_db)):
    return await auth_service.rotate_refresh_token(db, payload.refresh_token, payload.device_info)


@router.post("/logout", response_model=MessageResponse)
async def logout(
    payload: LogoutRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await auth_service.logout_session(db, payload.refresh_token, current_user.id)
    return MessageResponse(message="Logged out successfully.")


@router.post("/logout-all", response_model=MessageResponse)
async def logout_all(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await auth_service.logout_all_devices(db, current_user.id)
    return MessageResponse(message="All active sessions have been revoked.")


@router.post("/forgot-password", response_model=MessageResponse)
async def forgot_password(payload: ForgotPasswordRequest, db: AsyncSession = Depends(get_db)):
    await auth_service.resend_otp(db, payload.email, "RESET_PASSWORD")
    return MessageResponse(message="If an account matches that email, a password reset OTP has been sent.")


@router.post("/reset-password", response_model=MessageResponse)
async def reset_password(payload: ResetPasswordRequest, db: AsyncSession = Depends(get_db)):
    await auth_service.reset_password_with_otp(db, payload.email, payload.otp, payload.new_password)
    return MessageResponse(message="Password updated successfully. Please log in with your new password.")


@router.get("/me", response_model=UserResponse)
async def get_me(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await auth_service.build_user_response(db, current_user)
