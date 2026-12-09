from typing import List

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import AppError, NotFoundError
from app.models.identity import User
from app.models.payment import MerchantConfiguration
from app.schemas.payments import MerchantConfigCreate
from app.services.audit_service import record_audit_log


async def get_active_merchant_config(db: AsyncSession) -> MerchantConfiguration:
    settings = get_settings()
    cfg = (
        await db.execute(select(MerchantConfiguration).where(MerchantConfiguration.is_active.is_(True)))
    ).scalar_one_or_none()

    if not cfg:
        if settings.ENVIRONMENT != "production" and settings.ALLOW_DEV_MERCHANT_CONFIG:
            cfg = MerchantConfiguration(
                version=1,
                merchant_display_name=settings.DEV_MERCHANT_NAME,
                merchant_upi_id=settings.DEV_MERCHANT_UPI_ID,
                payment_instructions="Pay the exact amount via any UPI app (GPay, PhonePe, Paytm, BHIM) and return here.",
                environment="DEVELOPMENT",
                is_active=True,
            )
            db.add(cfg)
            await db.commit()
            return cfg
        raise NotFoundError("Centralized merchant UPI configuration is not configured.")

    if settings.ENVIRONMENT == "production" and cfg.environment != "PRODUCTION":
        raise AppError(
            "PRODUCTION_MERCHANT_NOT_CONFIGURED",
            "Production payments are disabled until an authorized administrator configures a PRODUCTION merchant account.",
            status_code=503,
        )
    return cfg


async def update_merchant_config(db: AsyncSession, payload: MerchantConfigCreate, actor: User) -> MerchantConfiguration:
    settings = get_settings()
    if settings.ENVIRONMENT == "production" and payload.environment != "PRODUCTION":
        raise AppError("INVALID_MERCHANT_ENV", "Cannot activate a DEVELOPMENT merchant configuration in production.")

    max_ver = (await db.execute(select(func.coalesce(func.max(MerchantConfiguration.version), 0)))).scalar_one()
    await db.execute(
        update(MerchantConfiguration)
        .where(MerchantConfiguration.is_active.is_(True))
        .values(is_active=False)
    )
    cfg = MerchantConfiguration(
        version=int(max_ver) + 1,
        merchant_display_name=payload.merchant_display_name.strip(),
        merchant_upi_id=payload.merchant_upi_id.strip(),
        merchant_qr_url=payload.merchant_qr_url,
        payment_instructions=payload.payment_instructions,
        environment=payload.environment,
        is_active=True,
        updated_by=actor.id,
    )
    db.add(cfg)
    await db.flush()
    await record_audit_log(
        db,
        action="MERCHANT_CONFIG_UPDATED",
        entity_type="merchant_configuration",
        entity_id=str(cfg.id),
        actor_user_id=actor.id,
        after_json={
            "version": cfg.version,
            "merchant_upi_id": cfg.merchant_upi_id,
            "environment": cfg.environment,
        },
    )
    await db.commit()
    return cfg


async def list_merchant_history(db: AsyncSession) -> List[MerchantConfiguration]:
    stmt = select(MerchantConfiguration).order_by(MerchantConfiguration.version.desc())
    return list((await db.execute(stmt)).scalars().all())
