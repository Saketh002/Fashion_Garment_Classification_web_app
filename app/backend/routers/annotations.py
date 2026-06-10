import json
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database import get_db
from models import Annotation, Image

router = APIRouter(tags=["annotations"])


class AnnotationCreate(BaseModel):
    text: str
    tags: Optional[List[str]] = []
    created_by: Optional[str] = None


def _serialize(ann: Annotation) -> dict:
    return {
        "id": ann.id,
        "image_id": ann.image_id,
        "text": ann.text,
        "tags": json.loads(ann.tags) if ann.tags else [],
        "is_ai_generated": ann.is_ai_generated,
        "created_at": ann.created_at.isoformat(),
        "created_by": ann.created_by,
    }


@router.post("/api/images/{image_id}/annotations", status_code=201)
def create_annotation(
    image_id: str,
    body: AnnotationCreate,
    db: Session = Depends(get_db),
):
    if not db.query(Image).filter(Image.id == image_id).first():
        raise HTTPException(status_code=404, detail="Image not found")

    ann = Annotation(
        image_id=image_id,
        text=body.text,
        tags=json.dumps(body.tags or []),
        is_ai_generated=False,
        created_by=body.created_by,
    )
    db.add(ann)
    db.commit()
    db.refresh(ann)
    return _serialize(ann)


@router.get("/api/images/{image_id}/annotations")
def list_annotations(image_id: str, db: Session = Depends(get_db)):
    if not db.query(Image).filter(Image.id == image_id).first():
        raise HTTPException(status_code=404, detail="Image not found")
    anns = db.query(Annotation).filter(Annotation.image_id == image_id).all()
    return [_serialize(a) for a in anns]


@router.delete("/api/annotations/{annotation_id}", status_code=204)
def delete_annotation(annotation_id: str, db: Session = Depends(get_db)):
    ann = db.query(Annotation).filter(Annotation.id == annotation_id).first()
    if not ann:
        raise HTTPException(status_code=404, detail="Annotation not found")
    if ann.is_ai_generated:
        raise HTTPException(status_code=403, detail="Cannot delete AI-generated annotations")
    db.delete(ann)
    db.commit()
