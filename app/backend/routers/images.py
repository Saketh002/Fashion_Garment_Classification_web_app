import os
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, BackgroundTasks
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import or_

from database import get_db
from models import Image, GarmentAttribute, Annotation

router = APIRouter(prefix="/api/images", tags=["images"])

UPLOAD_DIR = os.path.join(os.path.dirname(__file__), "..", "uploads")
ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp"}
MAX_SIZE_MB = 10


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


def _serialize(img: Image) -> dict:
    return {
        "id": img.id,
        "filename": img.filename,
        "original_name": img.original_name,
        "upload_timestamp": img.upload_timestamp.isoformat(),
        "classification_status": img.classification_status,
        "ai_description": img.ai_description,
        "attributes": _serialize_attrs(img.attributes),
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


@router.get("")
def list_images(
    q: Optional[str] = None,
    garment_type: Optional[str] = None,
    style: Optional[str] = None,
    material: Optional[str] = None,
    color: Optional[str] = None,
    pattern: Optional[str] = None,
    season: Optional[str] = None,
    occasion: Optional[str] = None,
    continent: Optional[str] = None,
    country: Optional[str] = None,
    city: Optional[str] = None,
    year: Optional[int] = None,
    month: Optional[int] = None,
    page: int = 1,
    page_size: int = 24,
    db: Session = Depends(get_db),
):
    query = db.query(Image).options(
        joinedload(Image.attributes),
        joinedload(Image.annotations),
    )

    # Full-text search via subquery to avoid fanout from annotation join
    if q:
        annotation_image_ids = (
            db.query(Annotation.image_id)
            .filter(Annotation.text.ilike(f"%{q}%"))
            .subquery()
        )
        query = query.filter(
            or_(
                Image.ai_description.ilike(f"%{q}%"),
                Image.id.in_(annotation_image_ids),
            )
        )

    # Attribute filters — join only when needed
    needs_attr_join = any([garment_type, style, material, color, pattern, season, occasion, continent, country, city, year, month])
    if needs_attr_join:
        query = query.join(Image.attributes, isouter=True)
        if garment_type:
            query = query.filter(GarmentAttribute.garment_type.ilike(f"%{garment_type}%"))
        if style:
            query = query.filter(GarmentAttribute.style.ilike(f"%{style}%"))
        if material:
            query = query.filter(GarmentAttribute.material.ilike(f"%{material}%"))
        if color:
            query = query.filter(GarmentAttribute.color_palette.ilike(f"%{color}%"))
        if pattern:
            query = query.filter(GarmentAttribute.pattern.ilike(f"%{pattern}%"))
        if season:
            query = query.filter(GarmentAttribute.season.ilike(f"%{season}%"))
        if occasion:
            query = query.filter(GarmentAttribute.occasion.ilike(f"%{occasion}%"))
        if continent:
            query = query.filter(GarmentAttribute.location_continent.ilike(f"%{continent}%"))
        if country:
            query = query.filter(GarmentAttribute.location_country.ilike(f"%{country}%"))
        if city:
            query = query.filter(GarmentAttribute.location_city.ilike(f"%{city}%"))
        if year:
            query = query.filter(GarmentAttribute.year == year)
        if month:
            query = query.filter(GarmentAttribute.month == month)

    total = query.count()
    images = (
        query.order_by(Image.upload_timestamp.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    return {"total": total, "page": page, "page_size": page_size, "items": [_serialize(img) for img in images]}


@router.get("/{image_id}")
def get_image(image_id: str, db: Session = Depends(get_db)):
    img = (
        db.query(Image)
        .options(joinedload(Image.attributes), joinedload(Image.annotations))
        .filter(Image.id == image_id)
        .first()
    )
    if not img:
        raise HTTPException(status_code=404, detail="Image not found")
    return _serialize(img)
