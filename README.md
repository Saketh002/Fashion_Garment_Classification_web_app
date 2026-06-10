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

57 garment images that were uploaded and manually verified through the app's UI. The set covers diverse categories: Western casual and formal wear (shirts, dresses, blazers, jeans), South Asian traditional wear (kurta, saree, lehenga, salwar kameez), outerwear (jackets, coats), athletic wear, evening/party wear, and cultural traditional dress.

Ground truth for each image is the stored DB prediction that was reviewed and confirmed correct via the browser UI.

### Methodology

Fresh GPT-4.1 classifications are run against each image and compared to the verified ground truth using semantic matching — substring containment plus a synonym table covering garment types, styles, materials, and occasions (e.g. "gown" matches "dress", "georgette" matches "silk", "nightlife" matches "evening"). Color palette uses partial-credit scoring (fraction of ground-truth colors found in prediction). Script: `eval/eval_db.py`.

### Running the evaluation

```bash
# Full run — calls OpenAI API for each image, saves cache
python eval/eval_db.py

# Use cached predictions to skip API calls
python eval/eval_db.py --cache eval/db_cache.json
```

### Results

Evaluated against 57 manually verified images. Matching uses semantic equivalence with a synonym table.

| Attribute     | Correct | Total | Accuracy |
|--------------|---------|-------|----------|
| garment_type  | 49      | 57    | 86.0%    |
| style         | 34      | 57    | 59.6%    |
| material      | 48      | 57    | 84.2%    |
| pattern       | 49      | 57    | 86.0%    |
| season        | 48      | 57    | 84.2%    |
| occasion      | 35      | 57    | 61.4%    |
| color_palette | 42      | 57    | 74.4%    |
| **overall**   | **305** | **399** | **76.5%** |

### Analysis

**Where the model performs well:**
- `garment_type` (86%) and `pattern` (86%) — visually concrete attributes are identified very consistently. The prompt rule to return one primary garment type was key here.
- `material` (84%) and `season` (84%) — fabric and seasonality are inferred reliably from visual texture and styling cues.
- `color_palette` (74%) — dominant colors are detected accurately; partial mismatches occur mainly on shade naming (e.g. "ivory" vs "off-white").

**Where the model struggles:**
- `style` (60%) — style is subjective and the boundary between adjacent categories (e.g. "minimalist" vs "classic", "festive ethnic" vs "traditional") is ambiguous. The model is often semantically correct but uses a different label.
- `occasion` (61%) — occasion overlaps heavily across categories (formal / business / evening); the model's inference is contextually reasonable but doesn't always match the stored label exactly.

**Improvement ideas:**
1. Allow multi-label scoring for `style` and `occasion` since many garments legitimately fit more than one category.
2. Expand the synonym table for style sub-categories (e.g. "festive ethnic" = "traditional festive").
3. Add few-shot examples in the prompt for ambiguous occasion contexts (outdoor formal vs casual).

## Known Limitations & What I Would Do Next

### AI / Classification

- **Color classification (in progress):** The model currently returns color names as free text (e.g. "neon yellow-green", "light mauve"), which makes exact matching harder and causes some filter misses. Next step: constrain the prompt to a fixed color vocabulary (e.g. red, pink, orange, yellow, green, blue, purple, brown, black, white, grey, beige, gold, silver) so colors are always filterable and comparable. Post-processing could then map free-text shades to the nearest canonical color.

- **Style and occasion accuracy:** At 60–61%, these are the weakest attributes. Both are subjective and context-dependent. The fix is to include 2–3 few-shot image+label examples in the prompt for boundary cases (e.g. "festive ethnic" vs "traditional", "evening" vs "party"). Multi-label support — letting the model return a ranked list rather than a single value — would also reflect how these categories naturally overlap.

- **Location inference:** The model infers country/continent from visual styling cues alone, which is unreliable for globally adopted styles (jeans, t-shirts). A practical improvement would be to make location fields optional and only populate them when the model's confidence is high (e.g. traditional or regional dress). Adding a `location_confidence` field to the schema would help the UI decide when to surface this data.

### Backend

- **No database indexes:** Filter queries on `garment_type`, `style`, `material`, `occasion`, and `season` run full table scans. Adding a composite index on the most-used filter columns in `GarmentAttribute` would keep response times fast as the image library grows.

- **In-memory semantic search:** The current implementation loads all image embeddings from the database on every search request and scores them in Python. This works fine up to a few hundred images but degrades beyond that. The right next step is to store embeddings in a vector store (e.g. pgvector if migrating to Postgres, or a lightweight FAISS index for SQLite) so similarity search runs as a single indexed query.

- **Classification status via polling:** The frontend polls individual images every 3 seconds to detect when classification completes. WebSocket push would reduce unnecessary requests and give instant feedback, especially when classifying multiple images at once.

### Frontend & Testing

- **E2E browser test selectors:** Three Playwright selectors need to be aligned with the actual rendered UI — specifically the `data-image-id` attribute on image cards (missing from `ImageCard.tsx`) and the annotation panel button/header text. These are quick fixes but the tests will fail until addressed.

- **No authentication:** The app is intentionally single-user with no auth, which is fine for a local PoC. For a shared or hosted deployment the minimum addition would be a simple API key header or HTTP Basic Auth on the FastAPI routes to prevent unauthorized uploads and deletions.
