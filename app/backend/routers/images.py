import json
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
    consumer_profile: Optional[str] = None,
    trend_notes: Optional[str] = None,
    page: int = 1,
    page_size: int = 24,
    db: Session = Depends(get_db),
):
    query = db.query(Image).options(
        joinedload(Image.attributes),
        joinedload(Image.annotations),
    )

    # Attribute filters — join only when needed
    needs_attr_join = any([
        garment_type, style, material, color, pattern, season, occasion,
        continent, country, city, year, month, consumer_profile, trend_notes,
    ])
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
        if consumer_profile:
            query = query.filter(GarmentAttribute.consumer_profile.ilike(f"%{consumer_profile}%"))
        if trend_notes:
            query = query.filter(GarmentAttribute.trend_notes.ilike(f"%{trend_notes}%"))

    # Semantic search when a text query is provided
    if q:
        return _semantic_search(q, query, page, page_size, db)

    total = query.count()
    images = (
        query.order_by(Image.upload_timestamp.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {"total": total, "page": page, "page_size": page_size, "items": [_serialize(img) for img in images]}


# Common spelling variants for South Asian garments and colours
_SPELL_FIX: dict[str, str] = {
    "kurtha": "kurta", "kurthi": "kurti", "kurthas": "kurtas",
    "shalwar": "salwar", "shalwaar": "salwar",
    "saari": "saree", "sari": "saree",
    "lehnga": "lehenga", "lehenge": "lehenga", "lehenga": "lehenga",
    "dopatta": "dupatta", "dupata": "dupatta",
    "churidaar": "churidar", "chooridar": "churidar",
    "anarkalli": "anarkali",
    "sherwani": "sherwani",
    "colour": "color", "colours": "colors",
    "grey": "gray",
}


def _build_all_text(img: "Image") -> str:
    """Return a single lowercased string of every searchable field on an image."""
    attrs = img.attributes
    color_str = ""
    if attrs and attrs.color_palette:
        try:
            colors = json.loads(attrs.color_palette)
            color_str = " ".join(c for c in colors if isinstance(c, str))
        except Exception:
            color_str = attrs.color_palette or ""

    ann_text = " ".join(
        " ".join(filter(None, [ann.text, ann.tags])) for ann in (img.annotations or [])
    )
    # ai_description appears twice — literal description matches outrank attribute-only hits
    return " ".join(filter(None, [
        img.original_name,
        img.ai_description, img.ai_description,
        attrs.garment_type if attrs else None,
        attrs.style if attrs else None,
        attrs.material if attrs else None,
        attrs.occasion if attrs else None,
        attrs.season if attrs else None,
        attrs.pattern if attrs else None,
        color_str or None,
        attrs.trend_notes if attrs else None,
        attrs.consumer_profile if attrs else None,
        attrs.location_continent if attrs else None,
        attrs.location_country if attrs else None,
        attrs.location_city if attrs else None,
        ann_text or None,
    ])).lower()


def _semantic_search(q: str, base_query, page: int, page_size: int, db: Session) -> dict:
    """
    Rank candidates by cosine similarity + keyword matching.

    Scoring rules:
    • Semantic embedding score is the base for images that have embeddings.
    • Keyword score runs on ALL candidates and takes the max with the semantic score.
    • For short queries (≤ 3 words) with some but not all words matched, the semantic
      score is penalised — this prevents "yellow kurtha" from returning white kurtas
      that score well semantically because "kurta" dominates the embedding.
    • Spell variants like "kurtha" are normalised before matching.
    """
    from search import embed_text, cosine_similarity

    candidates: list[Image] = base_query.all()
    if not candidates:
        return {"total": 0, "page": page, "page_size": page_size, "items": []}

    candidate_ids = {img.id for img in candidates}
    scores: dict[str, float] = {}

    # ── 0. Normalise query words (spell correction + tokenise) ────────────────
    q_lower = q.lower()
    raw_words = [w for w in q_lower.split() if len(w) >= 2]
    q_words = [_SPELL_FIX.get(w, w) for w in raw_words] or [q_lower]
    is_short = len(q_words) <= 3

    # ── 1. Build searchable text for every candidate once ─────────────────────
    text_cache: dict[str, str] = {img.id: _build_all_text(img) for img in candidates}

    # ── 2. Semantic similarity from stored embeddings ─────────────────────────
    semantic_ok = False
    try:
        query_emb = embed_text(q)
        attrs_rows = (
            db.query(GarmentAttribute.image_id, GarmentAttribute.embedding)
            .filter(
                GarmentAttribute.image_id.in_(candidate_ids),
                GarmentAttribute.embedding.isnot(None),
            )
            .all()
        )
        for image_id, emb_json in attrs_rows:
            scores[image_id] = cosine_similarity(query_emb, json.loads(emb_json))
        semantic_ok = bool(attrs_rows)
    except Exception:
        pass

    # ── 3. Keyword scoring — ALL candidates, takes max with semantic score ─────
    # For queries ≤ 2 words every word must match; for 3+ allow one miss.
    required_matches = len(q_words) if len(q_words) <= 2 else len(q_words) - 1

    for img in candidates:
        all_text = text_cache[img.id]
        matched = sum(1 for w in q_words if w in all_text)
        if matched >= required_matches:
            kw_score = 0.10 + 0.35 * (matched / len(q_words))
            scores[img.id] = max(scores.get(img.id, 0.0), kw_score)

    # ── 4. Annotation boost ───────────────────────────────────────────────────
    for img in candidates:
        ann_text = " ".join(
            " ".join(filter(None, [ann.text, ann.tags])) for ann in (img.annotations or [])
        ).lower()
        if any(w in ann_text for w in q_words):
            scores[img.id] = max(scores.get(img.id, 0.0), 0.45)

    # ── 5. Penalise semantic-only hits on short precise queries ───────────────
    # Problem: "yellow kurtha" → yellow dress scores ~0.65 semantically because
    # colour words dominate embeddings.  Even after 0.575× penalty it stays above
    # threshold.  We need a much harder knock for partial-keyword misses.
    #
    # Penalty table (match_frac = matched / total_words):
    #   1/2 words matched  → multiply by 0.25 + 0.10 × 0.5 = 0.30
    #   2/3 words matched  → multiply by 0.25 + 0.10 × 0.67 = 0.317
    #   0 words matched    → multiply by 0.55 (slight demote only — lets very high
    #                          semantic scores through for abstract queries like
    #                          "artisan market" where exact words may not appear)
    if semantic_ok and is_short:
        for img_id, score in list(scores.items()):
            all_text = text_cache.get(img_id, "")
            kw_matched = sum(1 for w in q_words if w in all_text)
            n = len(q_words)
            if kw_matched == 0:
                scores[img_id] = score * 0.55
            elif kw_matched < n:
                match_frac = kw_matched / n
                scores[img_id] = score * (0.25 + 0.10 * match_frac)

    # ── 6. Filter, sort, paginate ─────────────────────────────────────────────
    threshold = 0.35 if semantic_ok else 0.01
    ranked = sorted(
        [(img_id, score) for img_id, score in scores.items() if score >= threshold],
        key=lambda x: x[1],
        reverse=True,
    )

    total = len(ranked)
    page_ids = [img_id for img_id, _ in ranked[(page - 1) * page_size: page * page_size]]
    id_to_img = {img.id: img for img in candidates}
    page_images = [id_to_img[img_id] for img_id in page_ids if img_id in id_to_img]

    return {"total": total, "page": page, "page_size": page_size, "items": [_serialize(img) for img in page_images]}


@router.post("/{image_id}/retry", status_code=202)
def retry_classification(
    image_id: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    """Re-queue classification for a failed or stuck-pending image."""
    img = (
        db.query(Image)
        .options(joinedload(Image.attributes), joinedload(Image.annotations))
        .filter(Image.id == image_id)
        .first()
    )
    if not img:
        raise HTTPException(status_code=404, detail="Image not found")
    if img.classification_status == "complete":
        raise HTTPException(status_code=400, detail="Image is already classified")

    # Remove stale attributes so classifier writes a fresh record
    if img.attributes:
        db.delete(img.attributes)
    img.classification_status = "pending"
    img.ai_description = None
    db.commit()
    db.refresh(img)

    image_path = os.path.join(UPLOAD_DIR, img.filename)
    if not os.path.exists(image_path):
        raise HTTPException(status_code=404, detail="Image file not found on disk")

    from classifier import classify_and_store
    background_tasks.add_task(classify_and_store, img.id, image_path)

    return _serialize(img)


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


@router.delete("/{image_id}", status_code=204)
def delete_image(image_id: str, db: Session = Depends(get_db)):
    img = db.query(Image).filter(Image.id == image_id).first()
    if not img:
        raise HTTPException(status_code=404, detail="Image not found")

    file_path = os.path.join(UPLOAD_DIR, img.filename)
    db.delete(img)
    db.commit()

    if os.path.exists(file_path):
        os.remove(file_path)
