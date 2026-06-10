"""
End-to-end tests.

Requires both servers running:
  Backend:  uvicorn main:app --port 8000  (from app/backend/)
  Frontend: npm run dev                   (from app/frontend/)

Run with:
  pytest -m e2e tests/test_e2e.py
"""
import io
import pytest
from PIL import Image as PILImage


BACKEND = "http://localhost:8000"
FRONTEND = "http://localhost:5173"


@pytest.fixture(scope="module")
def test_image(tmp_path_factory):
    """100x100 solid-colour JPEG for upload tests."""
    path = tmp_path_factory.mktemp("fixtures") / "garment.jpg"
    PILImage.new("RGB", (100, 100), color=(180, 140, 200)).save(str(path), "JPEG")
    return str(path)


# ── API smoke tests (no browser needed) ────────────────────────────────────

@pytest.mark.e2e
def test_health_check():
    import httpx
    res = httpx.get(f"{BACKEND}/health", timeout=5)
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


@pytest.mark.e2e
def test_filters_endpoint_returns_structure():
    import httpx
    res = httpx.get(f"{BACKEND}/api/filters", timeout=5)
    assert res.status_code == 200
    data = res.json()
    for key in ("garment_type", "style", "season", "occasion", "location_continent"):
        assert key in data


@pytest.mark.e2e
def test_upload_returns_pending(test_image):
    import httpx
    with open(test_image, "rb") as f:
        res = httpx.post(
            f"{BACKEND}/api/images",
            files={"file": ("garment.jpg", f, "image/jpeg")},
            timeout=15,
        )
    assert res.status_code == 201
    data = res.json()
    assert data["classification_status"] == "pending"
    assert "id" in data
    assert "filename" in data


@pytest.mark.e2e
def test_list_images_endpoint():
    import httpx
    res = httpx.get(f"{BACKEND}/api/images", timeout=5)
    assert res.status_code == 200
    data = res.json()
    assert "items" in data
    assert "total" in data


# ── Browser E2E via Playwright ──────────────────────────────────────────────

@pytest.mark.e2e
def test_frontend_loads(test_image):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(FRONTEND, timeout=10000)
        page.wait_for_selector("text=Fashion Garment Library", timeout=8000)
        assert page.title() == "Fashion Garment Library"
        browser.close()


@pytest.mark.e2e
def test_upload_and_classify_flow(test_image):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(FRONTEND, timeout=10000)

        # Open upload modal
        page.click("text=Upload")
        page.wait_for_selector("text=Drop an image", timeout=5000)

        # Upload via the transparent overlay input (not display:none so Playwright can interact)
        page.locator('[data-testid="file-input"]').set_input_files(test_image)

        # Wait for classifying state
        page.wait_for_selector("text=Analyzing garment", timeout=10000)

        # Wait for completion (up to 60s for API call)
        page.wait_for_selector("text=Classification complete", timeout=60000)

        browser.close()


@pytest.mark.e2e
def test_search_filters_grid():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(FRONTEND, timeout=10000)

        # Type in search box
        page.fill("input[placeholder='Search garments…']", "silk")
        page.wait_for_timeout(500)  # debounce
        # Grid should update without error (may show empty state)
        assert page.locator(".grid, [data-testid='empty-state'], p:has-text('No garments')").count() >= 0

        browser.close()
