# Fashion Garment Classification Web App

AI-powered web app for fashion designers to upload, classify, search, and annotate garment inspiration images using Claude claude-opus-4-8.

## Architecture

```
app/
  backend/   FastAPI + SQLite — image upload, AI classification, search/filter, annotations
  frontend/  React (Vite) + Tailwind CSS — visual grid, dynamic filters, annotation UI
eval/        Classifier evaluation against labeled test set (50-100 images)
tests/       Unit (parser), integration (filters), and E2E (Playwright) tests
```

### Key Design Decisions

- **Claude claude-opus-4-8** for multimodal garment classification — single API call returns rich description + structured JSON attributes (type, style, material, color palette, pattern, season, occasion, consumer profile, trend notes, location context).
- **Dynamic filters** — all filter options derived from distinct values in DB, not hardcoded.
- **Annotation distinction** — `is_ai_generated` flag on Annotation model; UI shows "AI Generated" vs "Designer Note" badges.
- **SQLite** — zero-config for local PoC; swap `DATABASE_URL` for Postgres in production.
- **Async classification** — upload endpoint returns immediately; classification runs as a background task and updates status to `complete` or `failed`.

### Simplifying Assumptions

1. Single-user: no auth or session management.
2. Local filesystem image storage (not cloud object store).
3. SQLite for data persistence.
4. Classification polled by frontend (no WebSocket push).
5. Location context inferred by Claude from visual cues, not GPS/EXIF.

## Local Setup

### Prerequisites

- Python 3.11+
- Node.js 20+
- An Anthropic API key

### Backend

```bash
cd app/backend
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # macOS/Linux
pip install -r ../../requirements.txt
cp ../../.env.example ../../.env
# Edit .env and add your ANTHROPIC_API_KEY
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

## Evaluation

See [eval/README.md](eval/README.md) for methodology, dataset, and per-attribute accuracy results.

| Attribute       | Accuracy |
|----------------|----------|
| garment_type    | TBD      |
| style           | TBD      |
| material        | TBD      |
| occasion        | TBD      |
| location_context| TBD      |

Run the evaluation yourself:

```bash
cd eval
python eval.py
```
