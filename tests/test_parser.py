import json
import pytest

from classifier import parse_classification

VALID = {
    "description": "A flowing silk dress with floral embroidery.",
    "garment_type": "dress",
    "style": "bohemian",
    "material": "silk",
    "color_palette": ["ivory", "gold", "cream"],
    "pattern": "floral",
    "season": "spring",
    "occasion": "casual",
    "consumer_profile": "women 25-40",
    "trend_notes": "Artisan embroidery trending in SS2025.",
    "location_continent": "Europe",
    "location_country": "France",
    "location_city": "Paris",
}


def test_parse_valid_json():
    result = parse_classification(json.dumps(VALID))
    assert result["garment_type"] == "dress"
    assert result["style"] == "bohemian"
    assert isinstance(result["color_palette"], list)
    assert "ivory" in result["color_palette"]


def test_parse_strips_json_fence():
    wrapped = f"```json\n{json.dumps(VALID)}\n```"
    result = parse_classification(wrapped)
    assert result["garment_type"] == "dress"


def test_parse_strips_plain_fence():
    wrapped = f"```\n{json.dumps(VALID)}\n```"
    result = parse_classification(wrapped)
    assert result["material"] == "silk"


def test_parse_missing_optional_fields():
    minimal = {"garment_type": "jeans", "description": "Blue denim jeans."}
    result = parse_classification(json.dumps(minimal))
    assert result["garment_type"] == "jeans"
    assert result.get("style") is None


def test_parse_null_location_fields():
    data = {**VALID, "location_city": None, "location_country": None}
    result = parse_classification(json.dumps(data))
    assert result["location_city"] is None
    assert result["location_country"] is None


def test_parse_color_palette_is_list():
    result = parse_classification(json.dumps(VALID))
    assert isinstance(result["color_palette"], list)
    assert len(result["color_palette"]) == 3


def test_parse_invalid_json_raises():
    with pytest.raises(Exception):
        parse_classification("not valid json {{{")


def test_parse_empty_string_raises():
    with pytest.raises(Exception):
        parse_classification("")
