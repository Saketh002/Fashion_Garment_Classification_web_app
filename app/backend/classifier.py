import base64
import json
import mimetypes
import os
from typing import Any

from openai import OpenAI
from sqlalchemy.orm import Session

from database import SessionLocal
from models import GarmentAttribute, Image

_client = None


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI()  # reads OPENAI_API_KEY from env
    return _client


_PROMPT = """\
Analyze this garment image and return a single JSON object with exactly these fields:
- description: rich natural-language description of the full look (2-4 sentences)
- garment_type: primary garment category (e.g. "dress", "blazer", "jeans", "coat")
- style: aesthetic style (e.g. "minimalist", "streetwear", "bohemian", "formal")
- material: primary fabric/material (e.g. "silk", "denim", "wool", "cotton")
- color_palette: JSON array of up to 5 colors present (e.g. ["ivory", "camel", "black"])
- pattern: surface pattern (e.g. "solid", "stripes", "floral", "plaid", "none")
- season: most suitable season (e.g. "spring", "summer", "autumn", "winter", "all-season")
- occasion: best occasion (e.g. "casual", "business", "evening", "athletic", "formal")
- consumer_profile: target consumer description (e.g. "young professional woman 25-35")
- trend_notes: brief trend or cultural context (1-2 sentences)
- location_continent: continent this style is most associated with (or null)
- location_country: country this style is most associated with (or null)
- location_city: city this style is most associated with (or null)

Return ONLY valid JSON. No markdown fences, no explanation, no extra keys.\
"""


def parse_classification(raw: str) -> dict[str, Any]:
    """Parse model JSON response, stripping markdown fences if present."""
    text = raw.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
    return json.loads(text)


def classify_garment(image_path: str) -> dict[str, Any]:
    """Call gpt-4o with image bytes and return structured garment attributes."""
    mime, _ = mimetypes.guess_type(image_path)
    if mime not in ("image/jpeg", "image/png", "image/webp", "image/gif"):
        mime = "image/jpeg"

    with open(image_path, "rb") as f:
        image_data = base64.standard_b64encode(f.read()).decode("utf-8")

    client = _get_client()
    response = client.chat.completions.create(
        model="gpt-4o",
        max_tokens=1024,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:{mime};base64,{image_data}",
                            "detail": "high",
                        },
                    },
                    {"type": "text", "text": _PROMPT},
                ],
            }
        ],
    )

    return parse_classification(response.choices[0].message.content)


def classify_and_store(image_id: str, image_path: str) -> None:
    """Background task: classify image and persist results to DB."""
    db: Session = SessionLocal()
    try:
        img = db.query(Image).filter(Image.id == image_id).first()
        if not img:
            return

        result = classify_garment(image_path)

        img.ai_description = result.get("description", "")
        img.classification_status = "complete"

        color_palette = result.get("color_palette", [])
        attrs = GarmentAttribute(
            image_id=image_id,
            garment_type=result.get("garment_type"),
            style=result.get("style"),
            material=result.get("material"),
            color_palette=json.dumps(color_palette) if isinstance(color_palette, list) else color_palette,
            pattern=result.get("pattern"),
            season=result.get("season"),
            occasion=result.get("occasion"),
            consumer_profile=result.get("consumer_profile"),
            trend_notes=result.get("trend_notes"),
            location_continent=result.get("location_continent"),
            location_country=result.get("location_country"),
            location_city=result.get("location_city"),
        )
        db.add(attrs)
        db.commit()

    except Exception as exc:
        db.rollback()
        try:
            img = db.query(Image).filter(Image.id == image_id).first()
            if img:
                img.classification_status = "failed"
                db.commit()
        except Exception:
            pass
        raise exc
    finally:
        db.close()
