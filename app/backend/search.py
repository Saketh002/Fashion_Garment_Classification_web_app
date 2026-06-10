"""Semantic search helpers using OpenAI text-embedding-3-small."""
import json
import math
from openai import OpenAI

_client = None


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI()
    return _client


def cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def embed_text(text: str) -> list[float]:
    response = _get_client().embeddings.create(
        model="text-embedding-3-small",
        input=text.strip() or " ",
    )
    return response.data[0].embedding


def build_corpus_text(attrs: dict, description: str) -> str:
    """
    Build the text to embed for a classified image.
    Combines all structured fields + description so the embedding captures
    both semantic meaning and exact attribute values.
    """
    parts = []
    field_labels = [
        ("garment_type", "garment type"),
        ("style", "style"),
        ("material", "material"),
        ("pattern", "pattern"),
        ("season", "season"),
        ("occasion", "occasion"),
        ("location_continent", "continent"),
        ("location_country", "country"),
    ]
    for key, label in field_labels:
        val = attrs.get(key)
        if val:
            parts.append(f"{label}: {val}")

    colors = attrs.get("color_palette", [])
    if isinstance(colors, list) and colors:
        parts.append(f"colors: {', '.join(colors)}")

    consumer = attrs.get("consumer_profile")
    if consumer:
        parts.append(f"target consumer: {consumer}")

    if description:
        parts.append(description)

    return ". ".join(parts)
