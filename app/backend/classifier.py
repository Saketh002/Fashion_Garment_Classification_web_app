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
You are a fashion analyst. Analyze this garment image and return a single JSON object.

Rules you must follow:
1. Multiple people: focus exclusively on the most prominently visible or centrally placed person. Ignore others.
2. Held objects: ignore anything the subject is holding (drinks, phones, bags, food). Classify only what is worn on the body.
3. Garment type: when a top AND bottom are both clearly visible, name the more stylistically distinctive one, or combine them (e.g. "t-shirt and jeans", "blouse and trousers").
4. Occasion: infer from the setting, styling, and context. Use specific terms — do NOT default to "casual" for celebratory or nightlife scenes.

Return exactly these fields:
- description: rich natural-language description of the garment(s) on the primary subject (2-4 sentences). Describe what they wear, not what they are doing.
- garment_type: primary garment or outfit (e.g. "t-shirt", "dress", "blazer", "kurta", "t-shirt and jeans", "co-ord set")
- style: aesthetic style (e.g. "minimalist", "streetwear", "bohemian", "formal", "traditional", "festive", "party glam")
- material: primary fabric/material (e.g. "silk", "denim", "wool", "linen", "cotton", "polyester", "sequin")
- color_palette: JSON array of up to 5 dominant colors of the primary garments only — exclude background, skin, and hair
- pattern: surface pattern (e.g. "solid", "stripes", "floral", "plaid", "sequined", "embroidered", "none")
- season: most suitable season (e.g. "spring", "summer", "autumn", "winter", "all-season")
- occasion: be specific and accurate — choose from or model after: "casual", "business", "party", "festive", "nightlife", "evening", "formal", "wedding", "athletic", "beach", "outdoor". Never default to casual for a clearly celebratory or nightlife setting.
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
        model="gpt-4.1",
        max_tokens=1500,
        temperature=0,                                    # deterministic output
        response_format={"type": "json_object"},          # guaranteed valid JSON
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

        # Retry once on transient API failures (rate limits, timeouts, etc.)
        last_exc: Exception | None = None
        result: dict[str, Any] | None = None
        for attempt in range(2):
            try:
                result = classify_garment(image_path)
                last_exc = None
                break
            except Exception as exc:
                last_exc = exc
                if attempt == 0:
                    import time
                    time.sleep(4)
        if last_exc is not None:
            raise last_exc

        img.ai_description = result.get("description", "")
        img.classification_status = "complete"

        def norm(val: Any) -> str | None:
            """Lowercase + strip so filter values group consistently."""
            return val.strip().lower() if isinstance(val, str) and val.strip() else None

        color_palette = result.get("color_palette", [])
        if isinstance(color_palette, list):
            color_palette = [c.strip().lower() for c in color_palette if isinstance(c, str) and c.strip()]

        attrs = GarmentAttribute(
            image_id=image_id,
            garment_type=norm(result.get("garment_type")),
            style=norm(result.get("style")),
            material=norm(result.get("material")),
            color_palette=json.dumps(color_palette),
            pattern=norm(result.get("pattern")),
            season=norm(result.get("season")),
            occasion=norm(result.get("occasion")),
            consumer_profile=result.get("consumer_profile"),   # free text, keep as-is
            trend_notes=result.get("trend_notes"),             # free text, keep as-is
            location_continent=norm(result.get("location_continent")),
            location_country=norm(result.get("location_country")),
            location_city=norm(result.get("location_city")),
        )
        # Generate semantic embedding (best-effort — don't fail classification if this errors)
        try:
            from search import embed_text, build_corpus_text
            corpus = build_corpus_text(result, result.get("description", ""))
            attrs.embedding = json.dumps(embed_text(corpus))
        except Exception:
            pass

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
