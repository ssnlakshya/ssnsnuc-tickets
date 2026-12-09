from datetime import datetime
from typing import List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, model_validator


class RequestRegistrationOtpRequest(BaseModel):
    email: EmailStr


class VerifyRegistrationOtpRequest(BaseModel):
    email: EmailStr
    otp: str = Field(min_length=6, max_length=6)


class RegistrationAuthorizationResponse(BaseModel):
    registration_token: str
    email: str
    expires_in_seconds: int


class CompleteRegistrationRequest(BaseModel):
    registration_token: str = Field(min_length=16)
    full_name: str = Field(min_length=2, max_length=160)
    password: str = Field(min_length=8, max_length=128)
    confirm_password: Optional[str] = Field(default=None, min_length=8, max_length=128)
    institution: Literal["SSN", "SNUC", "EXTERNAL"] = "EXTERNAL"
    phone: Optional[str] = Field(default=None, max_length=24)
    department: Optional[str] = Field(default=None, max_length=120)
    year_of_study: Optional[str] = Field(default=None, max_length=32)
    roll_number: Optional[str] = Field(default=None, max_length=64)
    invite_token: Optional[str] = None


class ResendOtpRequest(BaseModel):
    email: EmailStr
    purpose: Literal["REGISTER_STUDENT", "VERIFY_EMAIL", "RESET_PASSWORD"] = "REGISTER_STUDENT"


class LoginRequest(BaseModel):
    identifier: Optional[str] = Field(default=None, min_length=1, max_length=255)
    email: Optional[str] = Field(default=None, min_length=1, max_length=255)
    password: str = Field(min_length=1, max_length=128)
    device_info: Optional[str] = Field(default=None, max_length=255)

    @model_validator(mode="after")
    def ensure_identifier(self) -> "LoginRequest":
        val = (self.identifier or self.email or "").strip()
        if not val:
            raise ValueError("Email or username is required.")
        self.identifier = val
        return self


class RefreshRequest(BaseModel):
    refresh_token: Optional[str] = Field(default=None, min_length=16)
    device_info: Optional[str] = Field(default=None, max_length=255)


class LogoutRequest(BaseModel):
    refresh_token: Optional[str] = Field(default=None, min_length=16)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    email: EmailStr
    otp: str = Field(min_length=6, max_length=6)
    new_password: str = Field(min_length=8, max_length=128)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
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


class UserMembershipSummary(BaseModel):
    organization_id: UUID
    organization_name: str
    organization_slug: str
    role_title: str


class WorkspaceAvailability(BaseModel):
    student: bool = True
    operations: bool = False
    admin: bool = False
    super_admin: bool = False
    default_route: str = "/"


class UserResponse(BaseModel):
    id: UUID
    email: str
    username: Optional[str] = None
    is_email_verified: bool
    is_institutionally_verified: bool = False
    must_change_password: bool = False
    is_active: bool
    is_suspended: bool
    last_login_at: Optional[datetime] = None
    created_at: datetime
    profile: Optional[UserProfileSchema] = None
    roles: List[RoleAssignmentSummary] = []
    permissions: List[str] = []
    memberships: List[UserMembershipSummary] = []
    workspaces: WorkspaceAvailability = Field(default_factory=WorkspaceAvailability)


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
