"""Backfill semantic search embeddings for existing garment_attributes with no embedding."""
import sys, os, json
sys.path.insert(0, os.path.dirname(__file__))

from database import engine, SessionLocal
from models import GarmentAttribute, Image
from search import embed_text, build_corpus_text
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), "..", "..", ".env"))

db = SessionLocal()
try:
    rows = (
        db.query(GarmentAttribute, Image)
        .join(Image, Image.id == GarmentAttribute.image_id)
        .filter(GarmentAttribute.embedding.is_(None))
        .all()
    )
    print(f"Found {len(rows)} garment_attributes without embeddings.")
    for i, (attr, img) in enumerate(rows, 1):
        try:
            attrs_dict = {
                "garment_type": attr.garment_type,
                "style": attr.style,
                "material": attr.material,
                "color_palette": json.loads(attr.color_palette) if attr.color_palette else [],
                "pattern": attr.pattern,
                "season": attr.season,
                "occasion": attr.occasion,
                "location_continent": attr.location_continent,
                "location_country": attr.location_country,
                "consumer_profile": attr.consumer_profile,
            }
            corpus = build_corpus_text(attrs_dict, img.ai_description or "")
            embedding = embed_text(corpus)
            attr.embedding = json.dumps(embedding)
            db.commit()
            print(f"  [{i}/{len(rows)}] {img.original_name} — embedded ({len(embedding)} dims)")
        except Exception as e:
            db.rollback()
            print(f"  [{i}/{len(rows)}] {img.original_name} — ERROR: {e}")
    print("Done.")
finally:
    db.close()
