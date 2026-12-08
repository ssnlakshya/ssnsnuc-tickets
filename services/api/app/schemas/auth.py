from datetime import datetime
from typing import List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=160)
    phone: Optional[str] = Field(default=None, max_length=24)
    institution: Literal["SSN", "SNUC", "EXTERNAL"] = "SSN"
    department: Optional[str] = Field(default=None, max_length=120)
    year_of_study: Optional[str] = Field(default=None, max_length=32)
    roll_number: Optional[str] = Field(default=None, max_length=64)


class VerifyEmailRequest(BaseModel):
    email: EmailStr
    otp: str = Field(min_length=6, max_length=6)


class ResendOtpRequest(BaseModel):
    email: EmailStr
    purpose: Literal["VERIFY_EMAIL", "RESET_PASSWORD"] = "VERIFY_EMAIL"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
    device_info: Optional[str] = Field(default=None, max_length=255)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=16)
    device_info: Optional[str] = Field(default=None, max_length=255)


class LogoutRequest(BaseModel):
    refresh_token: str = Field(min_length=16)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    email: EmailStr
    otp: str = Field(min_length=6, max_length=6)
    new_password: str = Field(min_length=8, max_length=128)


class UserProfileSchema(BaseModel):
    full_name: str
    phone: Optional[str] = None
    institution: str
    department: Optional[str] = None
    year_of_study: Optional[str] = None
    roll_number: Optional[str] = None
    avatar_url: Optional[str] = None


class RoleAssignmentSummary(BaseModel):
    id: UUID
    role_name: str
    organization_id: Optional[UUID] = None
    event_id: Optional[UUID] = None
    festival_id: Optional[UUID] = None
    is_active: bool


class UserResponse(BaseModel):
    id: UUID
    email: str
    is_email_verified: bool
    is_active: bool
    is_suspended: bool
    last_login_at: Optional[datetime] = None
    created_at: datetime
    profile: Optional[UserProfileSchema] = None
    roles: List[RoleAssignmentSummary] = []
    permissions: List[str] = []


class TokenPairResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in_seconds: int
    user: UserResponse


class UpdateProfileRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    phone: Optional[str] = Field(default=None, max_length=24)
    department: Optional[str] = Field(default=None, max_length=120)
    year_of_study: Optional[str] = Field(default=None, max_length=32)
    roll_number: Optional[str] = Field(default=None, max_length=64)
    avatar_url: Optional[str] = Field(default=None, max_length=500)


class AssignRoleRequest(BaseModel):
    user_id: UUID
    role_name: str
    organization_id: Optional[UUID] = None
    event_id: Optional[UUID] = None
    festival_id: Optional[UUID] = None


class SuspendUserRequest(BaseModel):
    is_suspended: bool
    reason: Optional[str] = Field(default=None, max_length=500)


class InstitutionalDomainRequest(BaseModel):
    domain: str = Field(min_length=3, max_length=120)
    institution: Literal["SSN", "SNUC"]
    is_active: bool = True
