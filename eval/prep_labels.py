"""
Download sample fashion images for evaluation.

Sourcing from Pexels (free to use, no sign-up required for static URLs).
Place downloaded images in eval/images/ matching the filenames in labeled_data.json.

Usage:
    python eval/prep_labels.py

Images are saved to eval/images/. Existing files are skipped.
"""
import os
import json
import urllib.request
import urllib.error

EVAL_DIR = os.path.dirname(__file__)
IMAGES_DIR = os.path.join(EVAL_DIR, "images")
LABELS_FILE = os.path.join(EVAL_DIR, "labeled_data.json")

# Publicly-accessible fashion images (Pexels CDN, free to use).
# Each URL corresponds to the filename in labeled_data.json.
IMAGE_URLS = {
    # ── Western basics / casual ──────────────────────────────────────────────
    "001_white_shirt.jpg":          "https://images.pexels.com/photos/297933/pexels-photo-297933.jpeg?w=400",
    "002_black_leather_jacket.jpg": "https://images.pexels.com/photos/1124468/pexels-photo-1124468.jpeg?w=400",
    "003_navy_blazer.jpg":          "https://images.pexels.com/photos/1043474/pexels-photo-1043474.jpeg?w=400",
    "004_floral_dress.jpg":         "https://images.pexels.com/photos/1162983/pexels-photo-1162983.jpeg?w=400",
    "005_ripped_jeans.jpg":         "https://images.pexels.com/photos/1082529/pexels-photo-1082529.jpeg?w=400",
    "006_red_evening_gown.jpg":     "https://images.pexels.com/photos/1536619/pexels-photo-1536619.jpeg?w=400",
    "007_striped_polo.jpg":         "https://images.pexels.com/photos/2220316/pexels-photo-2220316.jpeg?w=400",
    "008_yellow_raincoat.jpg":      "https://images.pexels.com/photos/2220318/pexels-photo-2220318.jpeg?w=400",
    "009_plaid_flannel_shirt.jpg":  "https://images.pexels.com/photos/1124465/pexels-photo-1124465.jpeg?w=400",
    "010_black_skinny_jeans.jpg":   "https://images.pexels.com/photos/1598505/pexels-photo-1598505.jpeg?w=400",
    # ── Knitwear / outerwear ─────────────────────────────────────────────────
    "011_cable_knit_sweater.jpg":   "https://images.pexels.com/photos/45982/pexels-photo-45982.jpeg?w=400",
    "012_athletic_leggings.jpg":    "https://images.pexels.com/photos/1954524/pexels-photo-1954524.jpeg?w=400",
    "013_trench_coat.jpg":          "https://images.pexels.com/photos/1183266/pexels-photo-1183266.jpeg?w=400",
    "014_denim_mini_skirt.jpg":     "https://images.pexels.com/photos/2220327/pexels-photo-2220327.jpeg?w=400",
    "015_oversized_hoodie.jpg":     "https://images.pexels.com/photos/1598507/pexels-photo-1598507.jpeg?w=400",
    # ── Smart / formal ───────────────────────────────────────────────────────
    "016_silk_blouse.jpg":          "https://images.pexels.com/photos/3622608/pexels-photo-3622608.jpeg?w=400",
    "017_printed_maxi_dress.jpg":   "https://images.pexels.com/photos/1462637/pexels-photo-1462637.jpeg?w=400",
    "018_sequin_cocktail_dress.jpg":"https://images.pexels.com/photos/2220329/pexels-photo-2220329.jpeg?w=400",
    "019_khaki_chinos.jpg":         "https://images.pexels.com/photos/1598508/pexels-photo-1598508.jpeg?w=400",
    "020_denim_jacket.jpg":         "https://images.pexels.com/photos/1598506/pexels-photo-1598506.jpeg?w=400",
    # ── Smart casual / bohemian ──────────────────────────────────────────────
    "021_turtleneck_sweater.jpg":   "https://images.pexels.com/photos/3622609/pexels-photo-3622609.jpeg?w=400",
    "022_floral_midi_skirt.jpg":    "https://images.pexels.com/photos/1462638/pexels-photo-1462638.jpeg?w=400",
    "023_puffer_jacket.jpg":        "https://images.pexels.com/photos/2220319/pexels-photo-2220319.jpeg?w=400",
    "024_linen_shirt.jpg":          "https://images.pexels.com/photos/2220317/pexels-photo-2220317.jpeg?w=400",
    "025_wrap_dress.jpg":           "https://images.pexels.com/photos/3622610/pexels-photo-3622610.jpeg?w=400",
    # ── New entries (026-050) ────────────────────────────────────────────────
    "026_mens_suit.jpg":            "https://images.pexels.com/photos/1300550/pexels-photo-1300550.jpeg?w=400",
    "027_graphic_tee.jpg":          "https://images.pexels.com/photos/1043473/pexels-photo-1043473.jpeg?w=400",
    "028_bomber_jacket.jpg":        "https://images.pexels.com/photos/1040945/pexels-photo-1040945.jpeg?w=400",
    "029_cargo_pants.jpg":          "https://images.pexels.com/photos/1598509/pexels-photo-1598509.jpeg?w=400",
    "030_slip_dress.jpg":           "https://images.pexels.com/photos/2220330/pexels-photo-2220330.jpeg?w=400",
    "031_wool_overcoat.jpg":        "https://images.pexels.com/photos/2219033/pexels-photo-2219033.jpeg?w=400",
    "032_athletic_shorts.jpg":      "https://images.pexels.com/photos/1954525/pexels-photo-1954525.jpeg?w=400",
    "033_pleated_skirt.jpg":        "https://images.pexels.com/photos/1462639/pexels-photo-1462639.jpeg?w=400",
    "034_velvet_blazer.jpg":        "https://images.pexels.com/photos/3622611/pexels-photo-3622611.jpeg?w=400",
    "035_palazzo_pants.jpg":        "https://images.pexels.com/photos/2220331/pexels-photo-2220331.jpeg?w=400",
    "036_sweatpants.jpg":           "https://images.pexels.com/photos/1598510/pexels-photo-1598510.jpeg?w=400",
    "037_lace_top.jpg":             "https://images.pexels.com/photos/3622612/pexels-photo-3622612.jpeg?w=400",
    "038_party_dress.jpg":          "https://images.pexels.com/photos/3622601/pexels-photo-3622601.jpeg?w=400",
    "039_wedding_dress.jpg":        "https://images.pexels.com/photos/1043475/pexels-photo-1043475.jpeg?w=400",
    "040_summer_shorts.jpg":        "https://images.pexels.com/photos/1154861/pexels-photo-1154861.jpeg?w=400",
    # South Asian traditional wear
    "041_kurta.jpg":                "https://images.pexels.com/photos/3622622/pexels-photo-3622622.jpeg?w=400",
    "042_saree.jpg":                "https://images.pexels.com/photos/3622623/pexels-photo-3622623.jpeg?w=400",
    "043_lehenga.jpg":              "https://images.pexels.com/photos/3622624/pexels-photo-3622624.jpeg?w=400",
    "044_salwar_kameez.jpg":        "https://images.pexels.com/photos/3622625/pexels-photo-3622625.jpeg?w=400",
    # East Asian / international
    "045_kimono_dress.jpg":         "https://images.pexels.com/photos/1462640/pexels-photo-1462640.jpeg?w=400",
    # Party / evening
    "046_velvet_dress.jpg":         "https://images.pexels.com/photos/2220332/pexels-photo-2220332.jpeg?w=400",
    # Everyday items
    "047_denim_overalls.jpg":       "https://images.pexels.com/photos/1124466/pexels-photo-1124466.jpeg?w=400",
    "048_mens_shorts.jpg":          "https://images.pexels.com/photos/2220308/pexels-photo-2220308.jpeg?w=400",
    "049_knit_cardigan.jpg":        "https://images.pexels.com/photos/45983/pexels-photo-45983.jpeg?w=400",
    "050_printed_blouse.jpg":       "https://images.pexels.com/photos/3622613/pexels-photo-3622613.jpeg?w=400",
}


def download_images():
    os.makedirs(IMAGES_DIR, exist_ok=True)
    with open(LABELS_FILE) as f:
        labels = json.load(f)

    filenames = {item["filename"] for item in labels}
    downloaded = skipped = failed = 0

    for filename in sorted(filenames):
        dest = os.path.join(IMAGES_DIR, filename)
        if os.path.exists(dest):
            print(f"  skip  {filename} (already exists)")
            skipped += 1
            continue

        url = IMAGE_URLS.get(filename)
        if not url:
            print(f"  WARN  {filename} — no URL configured, skipping")
            failed += 1
            continue

        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=15) as resp, open(dest, "wb") as out:
                out.write(resp.read())
            print(f"  OK    {filename}")
            downloaded += 1
        except urllib.error.URLError as e:
            print(f"  FAIL  {filename} — {e}")
            failed += 1

    print(f"\nDone: {downloaded} downloaded, {skipped} skipped, {failed} failed/missing.")
    if failed:
        print("Manually place missing images in eval/images/ before running eval.py.")


if __name__ == "__main__":
    download_images()
