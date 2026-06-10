"""One-off script to apply the embedding column migration to the live DB."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))

from database import engine, Base, run_migrations
from models import Image, GarmentAttribute, Annotation
from sqlalchemy import text

Base.metadata.create_all(bind=engine)
run_migrations()

with engine.connect() as c:
    cols = [r[1] for r in c.execute(text("PRAGMA table_info(garment_attributes)"))]
    print("garment_attributes columns:", cols)

    img_count = c.execute(text("SELECT COUNT(*) FROM images")).scalar()
    attr_count = c.execute(text("SELECT COUNT(*) FROM garment_attributes")).scalar()
    print(f"images: {img_count}  garment_attributes: {attr_count}")

    if attr_count > img_count:
        print("Cleaning up orphaned garment_attributes...")
        c.execute(text("DELETE FROM garment_attributes WHERE image_id NOT IN (SELECT id FROM images)"))
        c.commit()
        attr_count2 = c.execute(text("SELECT COUNT(*) FROM garment_attributes")).scalar()
        print(f"After cleanup — garment_attributes: {attr_count2}")
    else:
        print("No orphaned rows found.")
