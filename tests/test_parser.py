"""
Unit tests for the classifier output parser and classify_and_store normalisation.

Covers:
- parse_classification: valid JSON, markdown fences, missing fields, malformed input
- classify_and_store: attribute normalisation (lowercase/strip), free-text preservation,
  colour palette handling — tested via mocked API so no real network call is made
"""
import json
import os
import sys
import tempfile
import unittest.mock

import pytest
from PIL import Image as PILImage

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../app/backend"))

from classifier import parse_classification

# ── Shared mock response fixture ────────────────────────────────────────────

VALID_RESPONSE = {
    "description": "A flowing silk dress with floral embroidery.",
    "garment_type": "Dress",           # intentionally title-case to test norm()
    "style": "Bohemian",
    "material": "Silk",
    "color_palette": ["Ivory", "GOLD", "cream"],   # mixed case to test norm()
    "pattern": "floral",
    "season": "spring",
    "occasion": "casual",
    "consumer_profile": "Women 25-40",   # free text — must NOT be lowercased
    "trend_notes": "Artisan embroidery trending in SS2025.",  # free text
    "location_continent": "Europe",
    "location_country": "France",
    "location_city": "Paris",
}


@pytest.fixture
def mock_response():
    """Pytest fixture providing a mock Claude/OpenAI response dict."""
    return dict(VALID_RESPONSE)


# ── parse_classification unit tests ─────────────────────────────────────────

def test_parse_valid_json(mock_response):
    result = parse_classification(json.dumps(mock_response))
    assert result["garment_type"] == "Dress"
    assert result["style"] == "Bohemian"
    assert isinstance(result["color_palette"], list)
    assert "Ivory" in result["color_palette"]


def test_parse_strips_json_fence(mock_response):
    wrapped = f"```json\n{json.dumps(mock_response)}\n```"
    result = parse_classification(wrapped)
    assert result["garment_type"] == "Dress"


def test_parse_strips_plain_fence(mock_response):
    wrapped = f"```\n{json.dumps(mock_response)}\n```"
    result = parse_classification(wrapped)
    assert result["material"] == "Silk"


def test_parse_missing_optional_fields():
    """Parser must not crash when optional fields are absent."""
    minimal = {"garment_type": "jeans", "description": "Blue denim jeans."}
    result = parse_classification(json.dumps(minimal))
    assert result["garment_type"] == "jeans"
    assert result.get("style") is None
    assert result.get("occasion") is None


def test_parse_null_location_fields(mock_response):
    data = {**mock_response, "location_city": None, "location_country": None}
    result = parse_classification(json.dumps(data))
    assert result["location_city"] is None
    assert result["location_country"] is None


def test_parse_color_palette_is_list(mock_response):
    result = parse_classification(json.dumps(mock_response))
    assert isinstance(result["color_palette"], list)
    assert len(result["color_palette"]) == 3


def test_parse_invalid_json_raises():
    with pytest.raises(Exception):
        parse_classification("not valid json {{{")


def test_parse_empty_string_raises():
    with pytest.raises(Exception):
        parse_classification("")


def test_parse_free_text_fields_preserved(mock_response):
    """trend_notes and consumer_profile are free text and must be returned as-is."""
    result = parse_classification(json.dumps(mock_response))
    assert result["trend_notes"] == "Artisan embroidery trending in SS2025."
    assert result["consumer_profile"] == "Women 25-40"


def test_parse_extra_keys_ignored():
    """Parser must not crash when model returns unexpected extra keys."""
    data = {**VALID_RESPONSE, "unexpected_field": "some value"}
    result = parse_classification(json.dumps(data))
    assert result["garment_type"] == "Dress"
    assert result.get("unexpected_field") == "some value"   # pass-through is fine


# ── classify_and_store normalisation (mocked API) ───────────────────────────

def _make_test_image() -> str:
    """Write a tiny JPEG to a temp file and return its path."""
    tmp = tempfile.NamedTemporaryFile(suffix=".jpg", delete=False)
    PILImage.new("RGB", (10, 10), color=(100, 100, 100)).save(tmp.name, "JPEG")
    tmp.close()
    return tmp.name


@pytest.fixture
def test_image_path():
    path = _make_test_image()
    yield path
    os.unlink(path)


def test_classify_and_store_normalises_structured_fields(db, db_engine, test_image_path):
    """
    classify_and_store must lowercase + strip structured attribute fields
    (garment_type, style, material, etc.) before persisting them.
    """
    from classifier import classify_and_store
    from models import Image, GarmentAttribute
    from sqlalchemy.orm import sessionmaker

    img = Image(filename="test.jpg", original_name="test.jpg", classification_status="pending")
    db.add(img)
    db.commit()
    image_id = img.id   # capture before session state changes

    mock_result = dict(VALID_RESPONSE)  # garment_type="Dress", style="Bohemian", etc.

    # Give classify_and_store its own session from the same in-memory engine.
    # It will commit + close that session; our test `db` stays open.
    TestSession = sessionmaker(bind=db_engine)

    with unittest.mock.patch("classifier.classify_garment", return_value=mock_result), \
         unittest.mock.patch("classifier.SessionLocal", new=TestSession):
        classify_and_store(image_id, test_image_path)

    stored = db.query(GarmentAttribute).filter_by(image_id=image_id).first()
    assert stored is not None
    assert stored.garment_type == "dress"    # Dress → dress
    assert stored.style == "bohemian"        # Bohemian → bohemian
    assert stored.material == "silk"         # Silk → silk


def test_classify_and_store_normalises_color_palette(db, db_engine, test_image_path):
    """
    colour_palette list values must be lowercased and stored as a JSON string.
    """
    from classifier import classify_and_store
    from models import Image, GarmentAttribute
    from sqlalchemy.orm import sessionmaker

    img = Image(filename="col.jpg", original_name="col.jpg", classification_status="pending")
    db.add(img)
    db.commit()
    image_id = img.id

    mock_result = {**VALID_RESPONSE, "color_palette": ["Ivory", "GOLD", "Cream"]}

    TestSession = sessionmaker(bind=db_engine)

    with unittest.mock.patch("classifier.classify_garment", return_value=mock_result), \
         unittest.mock.patch("classifier.SessionLocal", new=TestSession):
        classify_and_store(image_id, test_image_path)

    stored = db.query(GarmentAttribute).filter_by(image_id=image_id).first()
    colors = json.loads(stored.color_palette)
    assert colors == ["ivory", "gold", "cream"]


def test_classify_and_store_preserves_free_text(db, db_engine, test_image_path):
    """
    consumer_profile and trend_notes are free text — they must not be lowercased.
    """
    from classifier import classify_and_store
    from models import Image, GarmentAttribute
    from sqlalchemy.orm import sessionmaker

    img = Image(filename="ft.jpg", original_name="ft.jpg", classification_status="pending")
    db.add(img)
    db.commit()
    image_id = img.id

    mock_result = {**VALID_RESPONSE, "consumer_profile": "Young women 20-35",
                   "trend_notes": "Artisan Embroidery trending SS2025."}

    TestSession = sessionmaker(bind=db_engine)

    with unittest.mock.patch("classifier.classify_garment", return_value=mock_result), \
         unittest.mock.patch("classifier.SessionLocal", new=TestSession):
        classify_and_store(image_id, test_image_path)

    stored = db.query(GarmentAttribute).filter_by(image_id=image_id).first()
    assert stored.consumer_profile == "Young women 20-35"
    assert stored.trend_notes == "Artisan Embroidery trending SS2025."


def test_classify_and_store_marks_failed_on_api_error(db, db_engine, test_image_path):
    """
    If the API call raises an exception (even after retry), the image status
    must be set to 'failed'.
    """
    from classifier import classify_and_store
    from models import Image
    from sqlalchemy.orm import sessionmaker

    img = Image(filename="fail.jpg", original_name="fail.jpg", classification_status="pending")
    db.add(img)
    db.commit()
    image_id = img.id

    TestSession = sessionmaker(bind=db_engine)

    with unittest.mock.patch("classifier.classify_garment", side_effect=RuntimeError("API down")), \
         unittest.mock.patch("classifier.SessionLocal", new=TestSession), \
         unittest.mock.patch("time.sleep"):   # skip the retry delay
        try:
            classify_and_store(image_id, test_image_path)
        except RuntimeError:
            pass

    # Expire the identity-map cache so we see classify_and_store's committed update
    db.expire_all()
    updated = db.query(Image).filter_by(id=image_id).first()
    assert updated.classification_status == "failed"
