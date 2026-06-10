import os
import uuid
from typing import Optional
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, BackgroundTasks
from sqlalchemy.orm import Session
from pydantic import BaseModel
from database import get_db
from models import Image

router = APIRouter(prefix="/api/images", tags=["images"])

UPLOAD_DIR = os.path.join(os.path.dirname(__file__), "..", "uploads")
ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp"}
MAX_SIZE_MB = 10


class ImageResponse(BaseModel):
    id: str
    filename: str
    original_name: str
    upload_timestamp: str
    classification_status: str
    ai_description: Optional[str]

    class Config:
        from_attributes = True


def _serialize(img: Image) -> dict:
    return {
        "id": img.id,
        "filename": img.filename,
        "original_name": img.original_name,
        "upload_timestamp": img.upload_timestamp.isoformat(),
        "classification_status": img.classification_status,
        "ai_description": img.ai_description,
        "attributes": _serialize_attrs(img.attributes) if img.attributes else None,
    }


def _serialize_attrs(attrs) -> dict | None:
    if attrs is None:
        return None
    import json
    return {
        "garment_type": attrs.garment_type,
        "style": attrs.style,
        "material": attrs.material,
        "color_palette": json.loads(attrs.color_palette) if attrs.color_palette else [],
        "pattern": attrs.pattern,
        "season": attrs.season,
        "occasion": attrs.occasion,
        "consumer_profile": attrs.consumer_profile,
        "trend_notes": attrs.trend_notes,
        "location_continent": attrs.location_continent,
        "location_country": attrs.location_country,
        "location_city": attrs.location_city,
        "year": attrs.year,
        "month": attrs.month,
    }


@router.post("", status_code=201)
async def upload_image(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(status_code=400, detail=f"Unsupported file type: {file.content_type}")

    content = await file.read()
    if len(content) > MAX_SIZE_MB * 1024 * 1024:
        raise HTTPException(status_code=400, detail=f"File exceeds {MAX_SIZE_MB}MB limit")

    ext = os.path.splitext(file.filename or "image.jpg")[1] or ".jpg"
    saved_filename = f"{uuid.uuid4()}{ext}"
    save_path = os.path.join(UPLOAD_DIR, saved_filename)

    os.makedirs(UPLOAD_DIR, exist_ok=True)
    with open(save_path, "wb") as f:
        f.write(content)

    img = Image(
        filename=saved_filename,
        original_name=file.filename or saved_filename,
        classification_status="pending",
    )
    db.add(img)
    db.commit()
    db.refresh(img)

    from classifier import classify_and_store
    background_tasks.add_task(classify_and_store, img.id, save_path)

    return _serialize(img)


@router.get("/{image_id}")
def get_image(image_id: str, db: Session = Depends(get_db)):
    img = db.query(Image).filter(Image.id == image_id).first()
    if not img:
        raise HTTPException(status_code=404, detail="Image not found")
    return _serialize(img)
