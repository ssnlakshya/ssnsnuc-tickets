import json
import os
from pathlib import Path
from typing import Optional
from uuid import uuid4

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import get_settings
from app.core.exceptions import AppError
from app.core.logging import get_logger

logger = get_logger(__name__)

ALLOWED_IMAGE_MIMES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}

MAX_IMAGE_BYTES = 5 * 1024 * 1024  # 5 MB


def _detect_image_mime(data: bytes) -> Optional[str]:
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


class StorageService:
    """S3/MinIO storage wrapper with local disk fallback for offline dev/test."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self.local_fallback_dir = Path("uploads_local")
        self._public_policy_applied = False

    def ensure_public_bucket_policy(self, client=None) -> None:
        if self._public_policy_applied:
            return
        bucket = self.settings.S3_BUCKET_PUBLIC
        s3 = client or self._get_s3_client()
        try:
            s3.head_bucket(Bucket=bucket)
        except ClientError:
            s3.create_bucket(Bucket=bucket)
        policy = {
            "Version": "2012-10-17",
            "Statement": [
                {
                    "Effect": "Allow",
                    "Principal": {"AWS": ["*"]},
                    "Action": ["s3:GetObject"],
                    "Resource": [f"arn:aws:s3:::{bucket}/*"],
                }
            ],
        }
        s3.put_bucket_policy(Bucket=bucket, Policy=json.dumps(policy))
        self._public_policy_applied = True

    def _get_s3_client(self):
        return boto3.client(
            "s3",
            endpoint_url=self.settings.S3_ENDPOINT_URL,
            aws_access_key_id=self.settings.S3_ACCESS_KEY,
            aws_secret_access_key=self.settings.S3_SECRET_KEY,
            region_name=self.settings.S3_REGION,
        )

    def upload_image(self, data: bytes, folder: str, declared_content_type: str, is_private: bool = False) -> dict:
        if len(data) == 0 or len(data) > MAX_IMAGE_BYTES:
            raise AppError("INVALID_FILE_SIZE", "Image must be between 1 byte and 5 MB.")

        detected_mime = _detect_image_mime(data)
        normalized_declared = "image/jpeg" if declared_content_type in {"image/jpg", "image/pjpeg"} else declared_content_type
        if detected_mime not in ALLOWED_IMAGE_MIMES or (
            normalized_declared and normalized_declared != "application/octet-stream" and detected_mime != normalized_declared
        ):
            raise AppError("INVALID_FILE_TYPE", "Only valid JPEG, PNG, and WEBP images are permitted.")

        ext = ALLOWED_IMAGE_MIMES[detected_mime]
        object_key = f"{folder.strip('/')}/{uuid4().hex}{ext}"
        bucket = self.settings.S3_BUCKET_PRIVATE if is_private else self.settings.S3_BUCKET_PUBLIC

        try:
            client = self._get_s3_client()
            try:
                client.head_bucket(Bucket=bucket)
            except ClientError:
                client.create_bucket(Bucket=bucket)
            if not is_private:
                self.ensure_public_bucket_policy(client)
            client.put_object(Bucket=bucket, Key=object_key, Body=data, ContentType=detected_mime)
            public_url = None if is_private else f"{self.settings.S3_PUBLIC_BASE_URL.rstrip('/')}/{object_key}"
            return {
                "bucket": bucket,
                "object_key": object_key,
                "content_type": detected_mime,
                "size_bytes": len(data),
                "public_url": public_url,
            }
        except (BotoCoreError, ClientError, OSError) as exc:
            logger.warning("s3_unavailable_using_local_fallback", error=str(exc))
            target = self.local_fallback_dir / bucket / object_key
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            public_url = None if is_private else f"/static/uploads/{bucket}/{object_key}"
            return {
                "bucket": bucket,
                "object_key": object_key,
                "content_type": detected_mime,
                "size_bytes": len(data),
                "public_url": public_url,
            }

    def check_health(self) -> bool:
        try:
            client = self._get_s3_client()
            client.list_buckets()
            return True
        except Exception:
            return False


storage_service = StorageService()
