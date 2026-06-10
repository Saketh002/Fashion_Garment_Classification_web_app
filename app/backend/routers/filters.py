import json

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import distinct

from database import get_db
from models import GarmentAttribute

router = APIRouter(prefix="/api/filters", tags=["filters"])


@router.get("")
def get_filters(db: Session = Depends(get_db)):
    def vals(col):
        return sorted([
            r[0] for r in db.query(distinct(col)).filter(col.isnot(None)).all()
            if r[0]
        ])

    # Extract distinct individual colours from the JSON-array color_palette column
    palette_rows = (
        db.query(GarmentAttribute.color_palette)
        .filter(GarmentAttribute.color_palette.isnot(None))
        .all()
    )
    color_set: set[str] = set()
    for (palette,) in palette_rows:
        try:
            for c in json.loads(palette):
                c = c.strip().lower()
                if c:
                    color_set.add(c)
        except Exception:
            pass
    colors = sorted(color_set)

    return {
        "garment_type": vals(GarmentAttribute.garment_type),
        "style": vals(GarmentAttribute.style),
        "material": vals(GarmentAttribute.material),
        "color": colors,
        "pattern": vals(GarmentAttribute.pattern),
        "season": vals(GarmentAttribute.season),
        "occasion": vals(GarmentAttribute.occasion),
        "consumer_profile": vals(GarmentAttribute.consumer_profile),
        "location_continent": vals(GarmentAttribute.location_continent),
        "location_country": vals(GarmentAttribute.location_country),
        "location_city": vals(GarmentAttribute.location_city),
    }
