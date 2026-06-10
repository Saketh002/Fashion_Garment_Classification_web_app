"""
Evaluation script for the garment classifier.

Usage:
    # From repo root
    python eval/eval.py

    # Dry-run: show what would be evaluated without calling the API
    python eval/eval.py --dry-run

    # Use cached predictions from a previous run
    python eval/eval.py --cache eval/predictions_cache.json

Outputs:
    - Per-attribute accuracy table
    - Confusion matrix for garment_type, style, material, occasion
    - JSON results saved to eval/results.json

Requirements:
    - OPENAI_API_KEY in .env (same as app)
    - pip install openai python-dotenv tabulate
    - Images in eval/images/  (run prep_labels.py first)
"""
import argparse
import json
import os
import sys

# ---------------------------------------------------------------------------
# Bootstrap: make sure we can import the backend classifier
# ---------------------------------------------------------------------------
REPO_ROOT = os.path.dirname(os.path.dirname(__file__))
BACKEND_DIR = os.path.join(REPO_ROOT, "app", "backend")
sys.path.insert(0, BACKEND_DIR)

from dotenv import load_dotenv
load_dotenv(os.path.join(REPO_ROOT, ".env"))

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

EVAL_DIR = os.path.dirname(__file__)
IMAGES_DIR = os.path.join(EVAL_DIR, "images")
LABELS_FILE = os.path.join(EVAL_DIR, "labeled_data.json")
RESULTS_FILE = os.path.join(EVAL_DIR, "results.json")
CACHE_DEFAULT = os.path.join(EVAL_DIR, "predictions_cache.json")


def load_labels() -> list[dict]:
    with open(LABELS_FILE) as f:
        return json.load(f)


def _normalise(val) -> str:
    if val is None:
        return ""
    return str(val).strip().lower()


def _normalise_list(val) -> list[str]:
    if isinstance(val, list):
        return [_normalise(v) for v in val if v]
    if isinstance(val, str):
        try:
            parsed = json.loads(val)
            if isinstance(parsed, list):
                return [_normalise(v) for v in parsed if v]
        except (json.JSONDecodeError, ValueError):
            pass
        return [_normalise(val)] if val.strip() else []
    return []


# ---------------------------------------------------------------------------
# Matching logic (per-attribute)
# ---------------------------------------------------------------------------

# Known synonyms — if predicted value contains any of these tokens,
# it counts as a match for the expected label.
SYNONYMS: dict[str, list[str]] = {
    # ---- Garment types -------------------------------------------------------
    "shirt":        ["shirt", "top", "button-down", "button down", "dress shirt"],
    "t-shirt":      ["t-shirt", "tee", "shirt"],
    "jeans":        ["jeans", "denim trousers", "denim pants", "denim shorts"],
    "trousers":     ["trousers", "pants", "chinos", "slacks", "cargo pants"],
    "gown":         ["gown", "dress", "evening gown"],
    "polo shirt":   ["polo", "polo shirt", "striped polo", "striped top"],
    "coat":         ["coat", "jacket", "outerwear", "anorak", "parka", "trench", "raincoat", "overcoat"],
    "jacket":       ["jacket", "coat", "outerwear", "blazer"],
    "blazer":       ["blazer", "jacket", "suit jacket"],
    "hoodie":       ["hoodie", "hooded sweatshirt", "sweatshirt", "oversized hoodie"],
    "sweater":      ["sweater", "jumper", "pullover", "knitwear", "knit sweater"],
    "blouse":       ["blouse", "top", "shirt"],
    "leggings":     ["leggings", "tights", "pants"],
    "skirt":        ["skirt", "pleated skirt"],
    "dress":        ["dress", "gown", "frock", "slip dress", "sleeveless dress"],
    "shorts":       ["shorts", "short"],
    "suit":         ["suit", "tailored suit"],
    "saree":        ["saree", "sari"],
    "kurta":        ["kurta", "kurtha"],
    "lehenga":      ["lehenga", "lehnga"],
    "salwar kameez": ["salwar", "kameez", "salwar kameez"],
    "sweatpants":   ["sweatpants", "jogger", "track pants"],
    "cardigan":     ["cardigan", "knitwear", "knit"],
    "overalls":     ["overalls", "dungarees"],

    # ---- Styles (constrained to our allowed list) ----------------------------
    # formal: covers both style and occasion usage (no duplicate key)
    "formal":       ["formal", "elegant", "evening wear", "black tie", "classic",
                     "sharp dressed", "evening"],
    "smart casual": ["smart casual", "business casual", "semi-formal", "preppy"],
    # casual: covers both style ("minimalist", "resort chic") and occasion ("everyday")
    "casual":       ["casual", "everyday", "relaxed", "laid-back", "minimalist",
                     "resort chic", "resort", "effortless", "clean cut", "daytime"],
    "streetwear":   ["streetwear", "street style", "urban", "retro streetwear",
                     "futuristic", "edgy", "hypebeast"],
    "bohemian":     ["bohemian", "boho", "eclectic", "hippie", "resort chic"],
    "sporty":       ["sporty", "athletic", "activewear", "sport", "athleisure",
                     "outdoor utilitarian", "performance"],
    "traditional":  ["traditional", "ethnic", "cultural", "heritage"],
    "minimalist":   ["minimalist", "clean", "simple", "monochromatic"],
    # festive: covers both style and occasion (holiday, cultural)
    "festive":      ["festive", "celebratory", "ethnic glam", "holiday", "cultural"],
    "party glam":   ["party glam", "glamorous", "glam", "party", "sequin", "sparkle", "nightlife"],

    # ---- Materials (single fabric synonyms) ----------------------------------
    "wool":         ["wool", "woollen", "worsted", "merino", "wool blend"],
    "cotton":       ["cotton", "cotton blend"],
    "denim":        ["denim", "jeans fabric"],
    "silk":         ["silk", "satin", "silky"],
    "synthetic":    ["synthetic", "polyester", "nylon", "technical fabric", "synthetic mesh"],
    "spandex":      ["spandex", "elastane", "lycra", "stretch fabric"],
    "knit":         ["knit", "knitwear", "knitted", "rib knit"],
    "flannel":      ["flannel", "brushed cotton", "plaid flannel"],
    "chiffon":      ["chiffon", "sheer", "lightweight fabric"],
    "satin":        ["satin", "glossy fabric"],
    "lace":         ["lace", "lacy", "crochet"],
    "velvet":       ["velvet", "velvetine"],
    "leather":      ["leather", "faux leather", "vegan leather"],
    "linen":        ["linen", "linen blend"],

    # ---- Occasions (merged with style keys above to avoid duplicate-key overwrite) -----
    # "casual", "formal", "festive" are defined above under Styles with combined synonyms.
    "sport":        ["sport", "athletic", "gym", "fitness", "athletic wear"],
    "outdoor":      ["outdoor", "sporty", "activewear", "casual outdoor", "beach"],
    "business casual": ["business casual", "smart casual", "office", "business", "professional"],
    "evening":      ["evening", "dinner", "nightout"],
    "party":        ["party", "cocktail", "nightlife", "glamorous evening", "club"],
    "wedding":      ["wedding", "bridal", "ceremony"],

    # ---- Patterns ------------------------------------------------------------
    "stripes":      ["stripe", "striped", "horizontal stripe", "pinstripe"],
    "plaid":        ["plaid", "tartan", "check", "checked", "checkered"],
    "floral":       ["floral", "flower", "botanical"],
    "cable knit":   ["cable knit", "cable-knit", "textured knit", "knit texture"],
    "solid":        ["solid", "plain", "no pattern", "none", "monochrome"],
    "sequined":     ["sequin", "sequined", "glitter", "metallic"],
    "abstract print": ["print", "printed", "graphic print", "pattern"],
    "embroidered":  ["embroidered", "embroidery", "embellished"],
}


def _synonyms_for(expected: str) -> list[str]:
    key = expected.lower().strip()
    return SYNONYMS.get(key, [key])


def attribute_match(expected: str, predicted: str) -> bool:
    """Return True if predicted value is semantically equivalent to expected."""
    exp = _normalise(expected)
    pred = _normalise(predicted)
    if not pred:
        return False
    if exp in pred or pred in exp:
        return True
    for syn in _synonyms_for(exp):
        if syn in pred or pred in syn:
            return True
    return False


def color_match(expected_colors: list[str], predicted_colors: list[str]) -> float:
    """Partial credit: fraction of expected colors found in prediction."""
    if not expected_colors:
        return 1.0
    if not predicted_colors:
        return 0.0
    hits = sum(1 for ec in expected_colors if any(attribute_match(ec, pc) for pc in predicted_colors))
    return hits / len(expected_colors)


# ---------------------------------------------------------------------------
# Classification
# ---------------------------------------------------------------------------

def classify_image(image_path: str) -> dict:
    """Run the classifier on a single image. Returns the parsed dict."""
    from classifier import classify_garment
    return classify_garment(image_path)


# ---------------------------------------------------------------------------
# Evaluation
# ---------------------------------------------------------------------------

SCALAR_ATTRS = ["garment_type", "style", "material", "pattern", "season", "occasion"]


def location_context_match(expected: dict, predicted: dict) -> bool | None:
    """
    Returns True if the predicted location (country or continent) matches the
    expected value, False if expected location is set but doesn't match, or
    None if no expected location is specified (excluded from stats).
    """
    exp_country = _normalise(expected.get("location_country", ""))
    exp_continent = _normalise(expected.get("location_continent", ""))
    if not exp_country and not exp_continent:
        return None   # no location ground truth — skip

    pred_country = _normalise(predicted.get("location_country", ""))
    pred_continent = _normalise(predicted.get("location_continent", ""))

    if exp_country and attribute_match(exp_country, pred_country):
        return True
    if exp_continent and attribute_match(exp_continent, pred_continent):
        return True
    return False


def evaluate_single(expected: dict, predicted: dict) -> dict[str, float | bool]:
    scores: dict[str, float | bool] = {}
    for attr in SCALAR_ATTRS:
        exp_val = expected.get(attr, "")
        pred_val = predicted.get(attr, "")
        scores[attr] = attribute_match(exp_val, pred_val) if exp_val else True

    exp_colors = _normalise_list(expected.get("color_palette", []))
    pred_colors = _normalise_list(predicted.get("color_palette", []))
    scores["color_palette"] = color_match(exp_colors, pred_colors) >= 0.5

    loc = location_context_match(expected, predicted)
    if loc is not None:
        scores["location_context"] = loc

    return scores


def build_confusion(results: list[dict], attr: str) -> dict[str, dict[str, int]]:
    """Build expected→predicted count matrix for a scalar attribute."""
    matrix: dict[str, dict[str, int]] = {}
    for r in results:
        exp = _normalise(r["expected"].get(attr, ""))
        pred = _normalise(r["predicted"].get(attr, ""))
        if not exp:
            continue
        matrix.setdefault(exp, {})
        matrix[exp][pred] = matrix[exp].get(pred, 0) + 1
    return matrix


def print_confusion(matrix: dict[str, dict[str, int]], attr: str):
    labels = sorted(matrix.keys())
    all_preds: set[str] = set()
    for row in matrix.values():
        all_preds.update(row.keys())
    pred_labels = sorted(all_preds)

    header_label = "expected \\ predicted"
    col_w = max(len(p) for p in pred_labels + [header_label]) + 2
    header = f"  {header_label:<{col_w}}" + "".join(f"{p:>{col_w}}" for p in pred_labels)
    print(header)
    print("  " + "-" * (col_w * (len(pred_labels) + 1)))
    for exp in labels:
        row = "  " + f"{exp:<{col_w}}"
        for pred in pred_labels:
            count = matrix[exp].get(pred, 0)
            row += f"{count:>{col_w}}"
        print(row)
    print()


def run_evaluation(labels: list[dict], cache: dict | None, dry_run: bool) -> list[dict]:
    results = []
    skipped = 0

    for item in labels:
        fname = item["filename"]
        img_path = os.path.join(IMAGES_DIR, fname)

        if not os.path.exists(img_path):
            print(f"  SKIP  {fname} — not found in eval/images/")
            skipped += 1
            continue

        if dry_run:
            print(f"  DRY   {fname}")
            continue

        # Use cached prediction if available
        if cache and fname in cache:
            predicted = cache[fname]
            print(f"  CACHE {fname}")
        else:
            print(f"  RUN   {fname} ...", end="", flush=True)
            try:
                predicted = classify_image(img_path)
                if cache is not None:
                    cache[fname] = predicted
                print(" done")
            except Exception as e:
                print(f" ERROR: {e}")
                skipped += 1
                continue

        scores = evaluate_single(item["expected"], predicted)
        results.append({
            "id": item["id"],
            "filename": fname,
            "expected": item["expected"],
            "predicted": predicted,
            "scores": scores,
        })

    if skipped:
        print(f"\n  ({skipped} item(s) skipped — missing images or errors)\n")

    return results


def print_report(results: list[dict]):
    if not results:
        print("\nNo results to report.")
        return

    all_attrs = SCALAR_ATTRS + ["color_palette", "location_context"]
    attr_scores: dict[str, list[float]] = {a: [] for a in all_attrs}

    for r in results:
        for attr in all_attrs:
            score = r["scores"].get(attr)
            if score is not None:
                attr_scores[attr].append(float(score))

    # Per-attribute accuracy table
    print("\n" + "=" * 55)
    print("  Per-Attribute Accuracy")
    print("=" * 55)
    print(f"  {'Attribute':<22} {'Correct':>8} {'Total':>8} {'Accuracy':>10}")
    print("  " + "-" * 51)
    overall_correct = overall_total = 0
    for attr in all_attrs:
        scores = attr_scores[attr]
        if not scores:
            continue
        correct = sum(1 for s in scores if s)
        total = len(scores)
        acc = correct / total if total else 0
        overall_correct += correct
        overall_total += total
        print(f"  {attr:<22} {correct:>8} {total:>8} {acc:>9.1%}")
    print("  " + "-" * 51)
    if overall_total:
        print(f"  {'OVERALL':<22} {overall_correct:>8} {overall_total:>8} {overall_correct/overall_total:>9.1%}")
    print("=" * 55)

    # Confusion matrices for key attributes
    for attr in ["garment_type", "style", "material", "occasion"]:
        matrix = build_confusion(results, attr)
        if matrix:
            print(f"\n  Confusion Matrix — {attr}")
            print_confusion(matrix, attr)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Evaluate garment classifier accuracy.")
    parser.add_argument("--dry-run", action="store_true", help="List images without calling the API.")
    parser.add_argument("--cache", metavar="FILE", nargs="?", const=CACHE_DEFAULT,
                        help="Path to JSON prediction cache. Creates file if it doesn't exist.")
    args = parser.parse_args()

    labels = load_labels()
    print(f"Loaded {len(labels)} labeled items from labeled_data.json\n")

    cache: dict | None = None
    if args.cache:
        if os.path.exists(args.cache):
            with open(args.cache) as f:
                cache = json.load(f)
            print(f"Loaded prediction cache ({len(cache)} entries) from {args.cache}\n")
        else:
            cache = {}
            print(f"Starting new prediction cache at {args.cache}\n")

    results = run_evaluation(labels, cache, args.dry_run)

    if args.cache and cache is not None:
        with open(args.cache, "w") as f:
            json.dump(cache, f, indent=2)
        print(f"\nPrediction cache saved to {args.cache}")

    if not args.dry_run:
        print_report(results)
        with open(RESULTS_FILE, "w") as f:
            json.dump(results, f, indent=2)
        print(f"\nFull results written to {RESULTS_FILE}")


if __name__ == "__main__":
    main()
