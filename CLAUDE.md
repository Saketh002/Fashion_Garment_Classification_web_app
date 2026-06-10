# Fashion Garment Classification Web App

## Project Context

Senior software developer interview assignment. Build an AI-powered web app for fashion designers to upload, classify, search, and annotate garment inspiration images.

**GitHub repo:** https://github.com/Saketh002/Fashion_Garment_Classification_web_app  
**Timebox:** ~1 day

---

## Assignment Requirements Summary

1. **Image Upload + AI Classification** — Upload garment photos; Claude returns rich natural-language description + structured attributes (type, style, material, color palette, pattern, season, occasion, consumer profile, trend notes, location context). Store both outputs.
2. **Search + Filtering** — Visual grid with dynamic filters (garment attributes + contextual: continent/country/city, year/month/season, designer). Full-text search across descriptions.
3. **Designer Annotations** — Users add tags, notes, observations. Searchable; visually distinguished from AI output.

---

## Required Repository Structure (from assignment)

```
/app        — application source
/eval       — evaluation script and labeled test set
/tests      — unit, integration, and end-to-end tests
README.md   — setup, architecture notes, and evaluation summary
```

---

## Tech Stack

| Layer | Choice | Reason |
|---|---|---|
| Backend | Python + FastAPI | Lightweight, async, minimal setup, great for file uploads |
| Database | SQLite + SQLAlchemy | Zero-config local setup, meets "minimal setup" requirement |
| Frontend | React (Vite) + Tailwind CSS | Fast visual grid, filter UI, clean components |
| AI Model | **`claude-opus-4-8`** (Anthropic) | Latest multimodal Claude; image input + structured output; Python SDK |
| Image Storage | Local filesystem (`app/backend/uploads/`) | Simple, no cloud dependency required |
| Testing | pytest (unit + integration) + Playwright (E2E) | Industry standard for FastAPI + React |

---

## AI Integration

**Model:** `claude-opus-4-8`  
**SDK:** `anthropic` Python package  
**Usage pattern:** Single API call per uploaded image with image bytes (base64) + structured output prompt.

```python
import anthropic, base64

client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from env

def classify_garment(image_path: str) -> dict:
    with open(image_path, "rb") as f:
        image_data = base64.standard_b64encode(f.read()).decode("utf-8")

    response = client.messages.create(
        model="claude-opus-4-8",
        max_tokens=1024,
        messages=[{
            "role": "user",
            "content": [
                {
                    "type": "image",
                    "source": {"type": "base64", "media_type": "image/jpeg", "data": image_data}
                },
                {
                    "type": "text",
                    "text": (
                        "Analyze this garment image and return a JSON object with these fields:\n"
                        "description (string, rich natural language),\n"
                        "garment_type, style, material, color_palette (list), pattern,\n"
                        "season, occasion, consumer_profile, trend_notes,\n"
                        "location_continent, location_country, location_city.\n"
                        "Return ONLY valid JSON, no markdown."
                    )
                }
            ]
        }]
    )
    import json
    return json.loads(response.content[0].text)
```

---

## Logical Commit Plan

The assignment explicitly states: **"Please commit in logical increments. We care about how you structure and communicate your work."**

Each commit should be atomic, buildable, and clearly scoped. Follow conventional commits format.

### Commit 1 — Project scaffold
```
feat: initialize project structure and tooling

- Create /app, /eval, /tests directory structure
- Add root README.md skeleton with architecture overview
- Add .gitignore, requirements.txt, package.json stubs
- Add .env.example with ANTHROPIC_API_KEY placeholder
```

### Commit 2 — Database schema
```
feat: define SQLite schema for images, metadata, and annotations

- SQLAlchemy models: Image, GarmentAttribute, Annotation
- Alembic migration or inline create_all for local dev
- Store AI description + structured JSON attributes separately
- Annotation model with is_ai_generated flag to distinguish sources
```

### Commit 3 — Image upload endpoint
```
feat: implement image upload and file storage endpoint

- POST /api/images — multipart form upload
- Save to uploads/ directory with UUID filename
- Return image record with id, filename, upload_timestamp
- Input validation: file type (jpg/png/webp), max size
```

### Commit 4 — Claude AI classification
```
feat: integrate Claude claude-opus-4-8 for garment classification

- classify_garment() function calling Anthropic Python SDK
- Parse structured JSON response into GarmentAttribute record
- Store both raw description and structured fields in DB
- Background task: classify after upload so endpoint returns fast
```

### Commit 5 — Search and filter API
```
feat: implement search and filter endpoints

- GET /api/images — list with pagination
- Query params: garment_type, style, material, color, occasion, etc.
- Contextual filters: continent, country, city, year, month, season
- Full-text search: q= param runs LIKE on description + annotation text
- Filters dynamically generated from distinct DB values (not hardcoded)
```

### Commit 6 — Annotations API
```
feat: add designer annotation endpoints

- POST /api/images/{id}/annotations — create annotation
- GET /api/images/{id}/annotations — list annotations
- DELETE /api/annotations/{id}
- Annotations included in full-text search
```

### Commit 7 — React frontend scaffold
```
feat: scaffold React frontend with Vite and Tailwind

- Vite + React project under app/frontend/
- Tailwind CSS config
- Layout: sidebar filters + main image grid
- API client module (fetch wrapper)
- Placeholder ImageGrid and FilterPanel components
```

### Commit 8 — Upload flow UI
```
feat: implement image upload UI with classification status

- UploadModal component with drag-and-drop
- Progress indicator while Claude classifies
- Display AI-generated attributes on image card
- Error state handling
```

### Commit 9 — Search and filter UI
```
feat: implement search bar and dynamic filter panel

- Filter options populated from GET /api/filters (distinct values)
- Multi-select filter chips for each attribute category
- Search input with debounce
- Image grid reacts to filter/search state
```

### Commit 10 — Designer annotation UI
```
feat: implement annotation panel with AI/designer distinction

- Annotation panel on image detail view
- Visual badge: "AI Generated" vs "Designer Note"
- Add/delete annotation inline
- Annotations searchable from main search bar
```

### Commit 11 — Unit tests
```
test: add unit tests for model output parser

- test_parser.py: parse valid JSON response → GarmentAttribute
- test_parser.py: handle missing optional fields gracefully
- test_parser.py: reject/handle malformed JSON from model
- pytest fixtures for mock Claude responses
```

### Commit 12 — Integration tests
```
test: add integration tests for filter behavior

- test_filters.py: location filter (continent → country → city)
- test_filters.py: time filter (year, month, season)
- test_filters.py: combined garment attribute filters
- test_filters.py: full-text search across descriptions + annotations
- Uses in-memory SQLite test DB
```

### Commit 13 — End-to-end test
```
test: add E2E test for upload → classify → filter flow

- test_e2e.py (Playwright): upload image → wait for classification
- Assert AI attributes appear on image card
- Apply a filter → assert grid updates
- Add annotation → assert appears with designer badge
```

### Commit 14 — Evaluation script
```
eval: add classifier evaluation script and labeled test set

- eval/eval.py: run classifier against labeled test images
- eval/labeled_data.json: 50-100 images with expected attributes
- Report per-attribute accuracy: garment_type, style, material, occasion
- Print confusion matrix for multi-class fields
- eval/README.md: methodology and results summary
```

### Commit 15 — Final README and cleanup
```
docs: complete README with setup, architecture, and evaluation results

- Local setup instructions (pip install, npm install, .env, uvicorn)
- Architecture decision notes and trade-offs
- Evaluation summary with per-attribute accuracy
- Known limitations and what would be done next
- Simplifying assumptions documented explicitly
```

---

## Directory Layout (full)

```
/
├── app/
│   ├── backend/
│   │   ├── main.py              # FastAPI app entrypoint
│   │   ├── models.py            # SQLAlchemy ORM models
│   │   ├── database.py          # DB session setup
│   │   ├── classifier.py        # Claude API integration
│   │   ├── routers/
│   │   │   ├── images.py        # upload, list, detail endpoints
│   │   │   ├── annotations.py   # annotation CRUD
│   │   │   └── filters.py       # dynamic filter values endpoint
│   │   └── uploads/             # stored image files (gitignored)
│   └── frontend/
│       ├── src/
│       │   ├── App.tsx
│       │   ├── components/
│       │   │   ├── ImageGrid.tsx
│       │   │   ├── ImageCard.tsx
│       │   │   ├── FilterPanel.tsx
│       │   │   ├── SearchBar.tsx
│       │   │   ├── UploadModal.tsx
│       │   │   └── AnnotationPanel.tsx
│       │   └── api/
│       │       └── client.ts
│       ├── index.html
│       ├── vite.config.ts
│       └── package.json
├── eval/
│   ├── eval.py
│   ├── labeled_data.json
│   └── images/                  # test image set (50-100 images)
├── tests/
│   ├── test_parser.py           # unit
│   ├── test_filters.py          # integration
│   └── test_e2e.py              # end-to-end (Playwright)
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

---

## Key Database Schema

```python
class Image(Base):
    id: UUID
    filename: str
    original_name: str
    upload_timestamp: datetime
    classification_status: str  # pending | complete | failed
    ai_description: str         # rich natural language from Claude

class GarmentAttribute(Base):
    id: UUID
    image_id: UUID (FK)
    garment_type: str
    style: str
    material: str
    color_palette: str          # JSON array stored as string
    pattern: str
    season: str
    occasion: str
    consumer_profile: str
    trend_notes: str
    location_continent: str
    location_country: str
    location_city: str
    year: int
    month: int

class Annotation(Base):
    id: UUID
    image_id: UUID (FK)
    text: str
    tags: str                   # JSON array
    is_ai_generated: bool       # False for designer annotations
    created_at: datetime
    created_by: str             # designer name/id
```

---

## Testing Requirements (from assignment)

| Test | File | What it covers |
|---|---|---|
| Unit | `tests/test_parser.py` | Parsing Claude JSON output → structured attributes |
| Integration | `tests/test_filters.py` | Filter behavior especially location + time filters |
| E2E | `tests/test_e2e.py` | Upload → classify → filter full flow |

---

## Evaluation Plan (from assignment)

- **Dataset:** 50-100 images from open-source fashion datasets (Pexels, DeepFashion)
- **Method:** Manually label expected attributes for each image, run classifier, compare
- **Report:** Per-attribute accuracy for garment_type, style, material, occasion, location_context
- **Analysis:** Where model performs well, where it struggles, improvement ideas

---

## Environment Variables

```bash
ANTHROPIC_API_KEY=sk-ant-...   # Required: Claude API key
DATABASE_URL=sqlite:///./fashion.db   # Optional: defaults to SQLite
```

---

## Local Dev Setup (for README)

```bash
# Backend
cd app/backend
pip install -r requirements.txt
cp ../../.env.example ../../.env   # add your ANTHROPIC_API_KEY
uvicorn main:app --reload --port 8000

# Frontend
cd app/frontend
npm install
npm run dev   # http://localhost:5173

# Tests
pytest tests/
```

---

## Simplifying Assumptions (document in README)

1. Single-user: no auth, no multi-user sessions
2. Local filesystem storage (not S3/cloud)
3. SQLite (not Postgres) — acceptable for PoC
4. Classification is async but polled by frontend (no WebSocket)
5. No image deduplication
6. Location context is extracted from image metadata/Claude inference, not GPS
