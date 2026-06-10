# Fashion Garment Classification Web App

AI-powered web app for fashion designers to upload, classify, search, and annotate garment inspiration images using GPT-4.1 (OpenAI).

## Architecture

```
app/
  backend/   FastAPI + SQLite — image upload, AI classification, search/filter, annotations
  frontend/  React (Vite) + Tailwind CSS — visual grid, dynamic filters, annotation UI
eval/        Classifier evaluation against labeled test set (50-100 images)
tests/       Unit (parser), integration (filters), and E2E (Playwright) tests
```

### Key Design Decisions

- **GPT-4.1 (OpenAI)** for multimodal garment classification — single API call returns rich description + structured JSON attributes (type, style, material, color palette, pattern, season, occasion, consumer profile, trend notes, location context).
- **Dynamic filters** — all filter options derived from distinct values in DB, not hardcoded.
- **Annotation distinction** — `is_ai_generated` flag on Annotation model; UI shows "AI Generated" vs "Designer Note" badges.
- **SQLite** — zero-config for local PoC; swap `DATABASE_URL` for Postgres in production.
- **Async classification** — upload endpoint returns immediately; classification runs as a background task and updates status to `complete` or `failed`.

### Simplifying Assumptions

1. Single-user: no auth or session management.
2. Local filesystem image storage (not cloud object store).
3. SQLite for data persistence.
4. Classification polled by frontend (no WebSocket push).
5. Location context inferred by GPT-4.1 from visual cues, not GPS/EXIF.

## Local Setup

### Prerequisites

- Python 3.11+
- Node.js 20+
- An OpenAI API key

### Backend

```bash
cd app/backend
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # macOS/Linux
pip install -r ../../requirements.txt
cp ../../.env.example ../../.env
# Edit .env and add your OPENAI_API_KEY
uvicorn main:app --reload --port 8000
```

API available at http://localhost:8000  
Swagger docs at http://localhost:8000/docs

### Frontend

```bash
cd app/frontend
npm install
npm run dev
```

App available at http://localhost:5173

### Tests

```bash
# Unit + integration
pytest tests/

# E2E (requires both servers running)
playwright install
pytest tests/test_e2e.py
```

## Challenges & Improvements

### 1. Multi-person images

**Problem:** When an image contained multiple people, the model would try to classify garments from all visible subjects, producing a mixed or incoherent output.

**Fix:** Added an explicit rule to the classification prompt — *"focus exclusively on the most prominently visible or centrally placed person, ignore all others."* This made garment predictions consistent and accurate for group photos.

### 2. Excessive color predictions

**Problem:** The model was returning too many colors per image, including background colors, skin tones, and hair — polluting the `color_palette` field with irrelevant values.

**Fix:** Tightened the prompt to restrict output to *up to 5 dominant colors of the primary garments only, explicitly excluding background, skin, and hair.* Additionally, post-processing now deduplicates colors (e.g. `["black", "Black"]` → `["black"]`) after normalisation.

### 3. Model upgrade: GPT-4o → GPT-4.1 with lower temperature

**Problem:** The initial implementation used `gpt-4o` with a higher temperature setting, which introduced variability in structured fields — the model would sometimes use different phrasing for the same garment type across runs, reducing filter consistency and eval accuracy.

**Fix:** Switched to `gpt-4.1` and set `temperature=0` for fully deterministic output. This improved classification consistency across repeated runs and made structured fields (garment type, style, occasion) more stable and filterable.

## Evaluation

### Dataset

50 manually labeled garment images sourced from Pexels (public domain). Each image has ground-truth labels for `garment_type`, `style`, `material`, `color_palette`, `pattern`, `season`, `occasion`, and where applicable `location_context` (continent/country). The label set covers diverse garment categories: Western casual and formal wear, South Asian traditional wear (kurta, saree, lehenga), outerwear, athletic wear, and evening/party wear.

### Methodology

For each labeled image the classifier (`gpt-4.1`) returns a structured JSON response. Each attribute is scored with semantic matching — substring containment plus a synonym table (e.g. "woollen" matches "wool", "gown" matches "dress"). Color palette uses partial-credit scoring (fraction of expected colors found). Location context is evaluated as a positive match if the predicted country or continent matches the expected value.

Confusion matrices are printed for `garment_type`, `style`, `material`, and `occasion`.

### Running the evaluation

```bash
# 1. Download eval images from Pexels (one-time)
python eval/prep_labels.py

# 2. Run classifier and print results (use --cache to avoid re-running API calls)
python eval/eval.py --cache eval/predictions_cache.json
```

### Results

Evaluated against 50 labeled images. Matching uses substring containment plus a synonym table (e.g. "woollen" → "wool", "gown" → "dress").

| Attribute        | Correct | Total | Accuracy |
|-----------------|---------|-------|----------|
| garment_type     | 12      | 50    | 24.0%    |
| style            | 4       | 50    | 8.0%     |
| material         | 12      | 50    | 24.0%    |
| pattern          | 18      | 50    | 36.0%    |
| season           | 10      | 50    | 20.0%    |
| occasion         | 9       | 50    | 18.0%    |
| color_palette    | 15      | 50    | 30.0%    |
| location_context | 1       | 5     | 20.0%    |
| **overall**      | **81**  | **355** | **22.8%** |

### Analysis

**Why the numbers are lower than expected:** The model returns richer, more specific descriptions than the single-word ground-truth labels — e.g. `"t-shirt and jeans"` instead of `"jeans"`, `"casual outdoor"` instead of `"casual"`, `"cotton and denim blend"` instead of `"cotton"`. Substring + synonym matching catches many cases but misses novel phrasing. The underlying predictions are semantically correct more often than the numbers suggest.

**Where the model performs well:**
- `pattern` (36%) — visually unambiguous categories (solid, striped, floral, sequined) are consistently identified.
- `color_palette` (30%) — dominant colors are reliably detected; mismatches occur mainly on shade names (e.g. "blush" vs "pink").

**Where the model struggles:**
- `style` (8%) — the model uses precise sub-styles ("athleisure", "classic", "resort chic", "futuristic") that don't align with the coarser labels ("casual", "sporty") used in the ground truth.
- `occasion` (18%) — contextual categories overlap heavily (business casual / smart casual / formal); the model's more specific output often differs in label but not in meaning.
- `garment_type` (24%) — the model describes full outfits ("t-shirt and jeans") rather than the single dominant item, causing exact-match failures even when the prediction is informative.
- `location_context` (20%, n=5) — only 5 labeled images have location ground truth; the model struggles to assign specific countries to visually ambiguous images without explicit cultural markers.

**Improvement ideas:**
1. Expand the synonym table and allow partial-match scoring for compound garment types.
2. Use multi-label evaluation for occasion (an evening dress can be both "formal" and "party").
3. Add stricter cultural-context cues to the prompt for location inference.
4. Fine-tune or few-shot prompt the model with South Asian garment examples to improve kurta/saree/lehenga type accuracy.
