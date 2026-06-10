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

    return {
        "garment_type": vals(GarmentAttribute.garment_type),
        "style": vals(GarmentAttribute.style),
        "material": vals(GarmentAttribute.material),
        "pattern": vals(GarmentAttribute.pattern),
        "season": vals(GarmentAttribute.season),
        "occasion": vals(GarmentAttribute.occasion),
        "location_continent": vals(GarmentAttribute.location_continent),
        "location_country": vals(GarmentAttribute.location_country),
        "location_city": vals(GarmentAttribute.location_city),
    }
