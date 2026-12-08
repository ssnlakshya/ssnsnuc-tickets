from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.storage import storage_service
from app.dependencies.auth import get_current_user
from app.models.identity import User
from app.models.operations import FileUpload

router = APIRouter(prefix="/uploads", tags=["Media Uploads"])


@router.post("/image")
async def upload_image(
    file: UploadFile = File(...),
    folder: str = Form(default="posters"),
    actor: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    data = await file.read()
    meta = storage_service.upload_image(
        data,
        folder=folder,
        declared_content_type=file.content_type or "application/octet-stream",
        is_private=False,
    )
    record = FileUpload(
        uploader_id=actor.id,
        bucket=meta["bucket"],
        object_key=meta["object_key"],
        content_type=meta["content_type"],
        size_bytes=meta["size_bytes"],
        visibility="PUBLIC",
        public_url=meta["public_url"],
    )
    db.add(record)
    await db.commit()
    return {"id": str(record.id), "url": meta["public_url"], "object_key": meta["object_key"]}
