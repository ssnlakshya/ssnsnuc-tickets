from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.dependencies.auth import get_current_user
from app.models.identity import User, UserProfile
from app.schemas.auth import UpdateProfileRequest, UserResponse
from app.services import auth_service
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/users", tags=["Users"])


@router.patch("/me/profile", response_model=UserResponse)
async def update_my_profile(
    payload: UpdateProfileRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    profile = (await db.execute(select(UserProfile).where(UserProfile.user_id == current_user.id))).scalar_one_or_none()
    if not profile:
        profile = UserProfile(user_id=current_user.id, full_name=payload.full_name or "Student", institution="SSN")
        db.add(profile)

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(profile, field, value)

    await record_audit_log(
        db,
        action="USER_PROFILE_UPDATED",
        entity_type="user_profile",
        entity_id=str(current_user.id),
        actor_user_id=current_user.id,
        after_json=updates,
    )
    await db.commit()
    return await auth_service.build_user_response(db, current_user)
