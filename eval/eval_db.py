"""
Evaluation script using actual uploaded images from the app database.

Ground truth = stored DB predictions (manually verified by the user).
Fresh predictions = new GPT-4.1 API calls on the same images.

Usage:
    python eval/eval_db.py                          # full run, saves cache
    python eval/eval_db.py --cache eval/db_cache.json  # use cached predictions
    python eval/eval_db.py --dry-run                # print image list only
"""
import argparse
import json
import os
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(__file__))
BACKEND_DIR = os.path.join(REPO_ROOT, "app", "backend")
sys.path.insert(0, BACKEND_DIR)

from dotenv import load_dotenv
load_dotenv(os.path.join(REPO_ROOT, ".env"))

# Point SQLAlchemy at the backend DB regardless of working directory
_db_path = os.path.join(BACKEND_DIR, "fashion.db")
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_db_path}")

UPLOADS_DIR = os.path.join(REPO_ROOT, "app", "backend", "uploads")
CACHE_FILE = os.path.join(os.path.dirname(__file__), "db_cache.json")
RESULTS_FILE = os.path.join(os.path.dirname(__file__), "db_results.json")

# ---------------------------------------------------------------------------
# Synonym / equivalence table — same as main eval.py
# ---------------------------------------------------------------------------
SYNONYMS: dict[str, list[str]] = {
    # garment types
    "dress": ["gown", "frock", "maxi", "midi", "mini dress", "sundress", "slip dress",
              "evening gown", "evening dress", "floral puff-sleeve dress", "shift dress",
              "co-ord dress", "bodycon", "romper dress"],
    "shirt": ["button-up", "button-down", "blouse", "top", "oxford", "linen shirt",
              "plaid button-up shirt", "plaid shirt"],
    "t-shirt": ["tee", "graphic tee", "polo", "polo shirt", "neon t-shirt"],
    "jeans": ["denim", "skinny jeans", "ripped jeans", "denim jeans"],
    "trousers": ["pants", "slacks", "chinos", "wide-leg trousers", "cargo pants",
                 "dress pants", "palazzo", "palazzo pants"],
    "skirt": ["midi skirt", "mini skirt", "maxi skirt", "floral skirt", "pleated skirt"],
    "blazer": ["sport coat", "suit jacket", "sport jacket", "blazer and trousers",
               "suit", "tuxedo", "nehru jacket"],
    "jacket": ["bomber jacket", "denim jacket", "leather jacket", "puffer jacket",
               "utility jacket", "windbreaker", "varsity jacket"],
    "coat": ["overcoat", "trench coat", "wool coat", "trench"],
    "hoodie": ["sweatshirt", "zip-up", "hooded sweatshirt"],
    "sweater": ["pullover", "knitwear", "jumper", "sweater vest", "knit top",
                "cable-knit", "turtleneck"],
    "kurta": ["kurta set", "kurta and trousers", "kurta and dhoti/lungi",
              "kurta and dhoti", "tunic", "nehru"],
    "saree": ["sari"],
    "lehenga": ["lehenga set", "lehenga choli"],
    "salwar kameez": ["salwar", "shalwar kameez", "salwar suit"],
    "traditional": ["robe", "traditional robe", "traditional robe and vest",
                    "traditional attire", "kaftan", "abaya", "cultural attire"],
    "co-ord": ["co-ord set", "matching set", "two-piece", "shirt and sundress"],
    "shorts": ["t-shirt and shorts", "t-shirt and shorts set", "athletic shorts"],
    "overalls": ["denim overalls", "jumpsuit", "romper"],
    # styles
    "casual": ["everyday", "relaxed", "laid-back", "casual sporty", "casual chic",
               "smart-casual", "classic", "outdoor utilitarian"],
    "formal": ["classic", "elegant", "sophisticated", "business formal",
               "traditional formal", "formal traditional"],
    "traditional": ["ethnic", "cultural", "festive ethnic", "cultural/traditional",
                    "heritage", "festive"],
    "streetwear": ["urban", "street", "hip-hop"],
    "bohemian": ["boho", "free-spirit", "romantic bohemian", "feminine"],
    "party glam": ["glam", "glamorous", "sequin", "festive glam", "nightlife"],
    "minimalist": ["clean", "simple", "modern minimalist"],
    "formal": ["smart", "professional", "office", "business"],
    # materials
    "cotton": ["denim", "canvas", "jersey", "knit", "chambray", "linen",
               "cotton blend", "cotton-linen"],
    "wool": ["cashmere", "merino", "tweed", "wool blend", "knit"],
    "silk": ["satin", "charmeuse", "crepe", "chiffon", "georgette"],
    "synthetic": ["polyester", "nylon", "spandex", "lycra", "sequin",
                  "sequined fabric", "tulle", "net", "lace"],
    "velvet": ["velour"],
    "leather": ["faux leather", "vegan leather", "suede"],
    "linen": ["linen blend"],
    # occasions
    "casual": ["everyday", "weekend", "outdoor", "sport", "athletic"],
    "formal": ["business", "office", "corporate", "business casual"],
    "evening": ["nightlife", "night out", "cocktail", "dinner", "gala"],
    "party": ["celebration", "festive", "club", "party glam"],
    "wedding": ["bridal", "nuptial"],
    # seasons
    "all-season": ["year-round", "versatile"],
    "autumn": ["fall"],
    "spring": ["transitional"],
}


def synonyms_for(val: str) -> set[str]:
    val = val.strip().lower()
    result = {val}
    for canonical, alts in SYNONYMS.items():
        group = {canonical.lower()} | {a.lower() for a in alts}
        if val in group:
            result |= group
    return result


def attr_match(predicted: str | None, ground_truth: str | None) -> bool:
    if not predicted or not ground_truth:
        return predicted == ground_truth
    p, g = predicted.strip().lower(), ground_truth.strip().lower()
    if p == g:
        return True
    if p in g or g in p:
        return True
    syn_p = synonyms_for(p)
    syn_g = synonyms_for(g)
    return bool(syn_p & syn_g)


def color_score(predicted: list[str], ground_truth: list[str]) -> float:
    if not ground_truth:
        return 1.0
    if not predicted:
        return 0.0
    hits = sum(
        1 for g in ground_truth
        if any(attr_match(p, g) for p in predicted)
    )
    return hits / len(ground_truth)


# ---------------------------------------------------------------------------
# Load ground truth from database
# ---------------------------------------------------------------------------
def load_ground_truth() -> list[dict]:
    from database import SessionLocal
    from models import Image, GarmentAttribute

    db = SessionLocal()
    images = db.query(Image).filter(Image.classification_status == "complete").all()
    records = []
    for img in images:
        attrs = db.query(GarmentAttribute).filter_by(image_id=img.id).first()
        if not attrs:
            continue
        image_path = os.path.join(UPLOADS_DIR, img.filename)
        if not os.path.exists(image_path):
            continue
        records.append({
            "image_path": image_path,
            "filename": img.filename,
            "original_name": img.original_name,
            "gt": {
                "garment_type": attrs.garment_type or "",
                "style": attrs.style or "",
                "material": attrs.material or "",
                "pattern": attrs.pattern or "",
                "season": attrs.season or "",
                "occasion": attrs.occasion or "",
                "color_palette": json.loads(attrs.color_palette or "[]"),
            },
        })
    db.close()
    return records


# ---------------------------------------------------------------------------
# Run fresh classification
# ---------------------------------------------------------------------------
def run_predictions(records: list[dict], cache: dict) -> dict:
    from classifier import classify_garment

    for i, rec in enumerate(records):
        key = rec["filename"]
        if key in cache:
            print(f"  [{i+1}/{len(records)}] cached  — {rec['original_name']}")
            continue
        print(f"  [{i+1}/{len(records)}] calling API — {rec['original_name']}")
        try:
            pred = classify_garment(rec["image_path"])
            cache[key] = pred
        except Exception as exc:
            print(f"    ERROR: {exc}")
            cache[key] = None
    return cache


# ---------------------------------------------------------------------------
# Score predictions
# ---------------------------------------------------------------------------
ATTRS = ["garment_type", "style", "material", "pattern", "season", "occasion"]


def score(records: list[dict], cache: dict) -> dict:
    counts: dict[str, dict] = {a: {"correct": 0, "total": 0} for a in ATTRS}
    counts["color_palette"] = {"correct": 0.0, "total": 0}

    per_image = []
    for rec in records:
        pred_raw = cache.get(rec["filename"])
        if pred_raw is None:
            continue
        gt = rec["gt"]

        row = {"original_name": rec["original_name"], "gt": gt, "pred": {}, "scores": {}}

        # normalise predicted values the same way classify_and_store does
        pred: dict = {}
        for a in ATTRS:
            v = pred_raw.get(a)
            pred[a] = v.strip().lower() if isinstance(v, str) and v.strip() else ""
        cp_raw = pred_raw.get("color_palette", [])
        if isinstance(cp_raw, list):
            seen: list[str] = []
            for c in cp_raw:
                if isinstance(c, str) and c.strip():
                    v = c.strip().lower()
                    if v not in seen:
                        seen.append(v)
            pred["color_palette"] = seen
        else:
            pred["color_palette"] = []

        row["pred"] = pred

        for a in ATTRS:
            match = attr_match(pred.get(a), gt.get(a))
            counts[a]["correct"] += int(match)
            counts[a]["total"] += 1
            row["scores"][a] = match

        cs = color_score(pred["color_palette"], gt["color_palette"])
        counts["color_palette"]["correct"] += cs
        counts["color_palette"]["total"] += 1
        row["scores"]["color_palette"] = round(cs, 2)

        per_image.append(row)

    return {"counts": counts, "per_image": per_image}


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------
def print_report(result: dict) -> None:
    counts = result["counts"]
    print("\n" + "=" * 60)
    print("EVALUATION RESULTS  (ground truth = verified DB predictions)")
    print("=" * 60)
    print(f"{'Attribute':<20} {'Correct':>8} {'Total':>7} {'Accuracy':>10}")
    print("-" * 60)

    total_correct = total_items = 0
    for attr in ATTRS + ["color_palette"]:
        c = counts[attr]
        acc = c["correct"] / c["total"] * 100 if c["total"] else 0
        label = attr.replace("_", " ").title()
        print(f"{label:<20} {c['correct']:>8.1f} {c['total']:>7} {acc:>9.1f}%")
        total_correct += c["correct"]
        total_items += c["total"]

    overall = total_correct / total_items * 100 if total_items else 0
    print("-" * 60)
    print(f"{'Overall':<20} {total_correct:>8.1f} {total_items:>7} {overall:>9.1f}%")
    print("=" * 60)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", default=CACHE_FILE)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    print("Loading ground truth from database...")
    records = load_ground_truth()
    print(f"  Found {len(records)} classified images with uploads on disk.")

    if args.dry_run:
        for r in records:
            print(f"  {r['original_name']}  |  gt: {r['gt']['garment_type']}")
        return

    cache: dict = {}
    if os.path.exists(args.cache):
        with open(args.cache) as f:
            cache = json.load(f)
        print(f"Loaded {len(cache)} cached predictions from {args.cache}")

    print(f"\nRunning fresh classifications ({len(records)} images)...")
    cache = run_predictions(records, cache)

    with open(args.cache, "w") as f:
        json.dump(cache, f, indent=2)
    print(f"Cache saved: {args.cache}")

    result = score(records, cache)

    with open(RESULTS_FILE, "w") as f:
        json.dump(result["counts"], f, indent=2)

    print_report(result)


if __name__ == "__main__":
    main()
