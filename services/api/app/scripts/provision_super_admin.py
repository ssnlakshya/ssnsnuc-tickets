import argparse
import asyncio
import getpass
import os
import sys

from sqlalchemy import or_, select

from app.core.database import get_session_factory
from app.core.rbac_constants import ROLE_SUPER_ADMIN
from app.core.security import hash_password
from app.models.identity import User, UserProfile
from app.scripts.seed_dev import seed_rbac_and_policies
from app.services.audit_service import record_audit_log
from app.services.rbac_service import assign_role_to_user


async def provision_super_admin(
    *,
    email: str,
    username: str | None,
    password: str,
    full_name: str,
) -> None:
    factory = get_session_factory()
    async with factory() as db:
        await seed_rbac_and_policies(db)
        norm_email = email.strip().lower()
        norm_username = username.strip().lower() if username and username.strip() else None

        conds = [User.email == norm_email]
        if norm_username:
            conds.append(User.username == norm_username)
        user = (await db.execute(select(User).where(or_(*conds)))).scalar_one_or_none()
        if user:
            user.password_hash = hash_password(password)
            user.is_active = True
            user.is_email_verified = True
            user.is_suspended = False
            if norm_username:
                user.username = norm_username
        else:
            user = User(
                email=norm_email,
                username=norm_username,
                password_hash=hash_password(password),
                is_email_verified=True,
                is_institutionally_verified=True,
                must_change_password=False,
                is_active=True,
                is_suspended=False,
            )
            db.add(user)
            await db.flush()
            db.add(
                UserProfile(
                    user_id=user.id,
                    full_name=full_name.strip(),
                    institution="SSN",
                )
            )
            await db.flush()

        await assign_role_to_user(db, user_id=user.id, role_name=ROLE_SUPER_ADMIN, assigned_by=None)
        await record_audit_log(
            db,
            action="SUPER_ADMIN_PROVISIONED",
            entity_type="user",
            entity_id=str(user.id),
            actor_user_id=user.id,
            after_json={"email": norm_email, "username": norm_username},
        )
        await db.commit()
        print(f"Super Admin provisioned successfully for {norm_email}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Provision or update a Super Admin account without hardcoding passwords")
    parser.add_argument("--email", default=os.getenv("INITIAL_SUPER_ADMIN_EMAIL"))
    parser.add_argument("--username", default=os.getenv("INITIAL_SUPER_ADMIN_USERNAME"))
    parser.add_argument("--name", default=os.getenv("INITIAL_SUPER_ADMIN_NAME", "SSN Lakshya Super Admin"))
    args = parser.parse_args()

    email = args.email or input("Super Admin Email: ").strip()
    if not email:
        print("ERROR: Email is required.", file=sys.stderr)
        return 1

    password = os.getenv("INITIAL_SUPER_ADMIN_PASSWORD") or getpass.getpass("Super Admin Password (min 8 chars): ")
    if len(password) < 8:
        print("ERROR: Password must be at least 8 characters.", file=sys.stderr)
        return 1

    asyncio.run(
        provision_super_admin(
            email=email,
            username=args.username,
            password=password,
            full_name=args.name,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
