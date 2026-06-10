"""
End-to-end tests.

Requires both servers running for Playwright tests:
  Backend:  uvicorn main:app --port 8000  (from app/backend/)
  Frontend: npm run dev                   (from app/frontend/)

API smoke tests and annotation/filter API tests run without a browser.

Run:
  pytest -m e2e tests/test_e2e.py           # all E2E tests
  pytest -m "e2e and not browser" ...       # API tests only
  pytest -m "e2e and browser" ...           # browser (Playwright) only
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


# ── API smoke tests (no browser) ─────────────────────────────────────────────

@pytest.mark.e2e
def test_health_check():
    import httpx
    res = httpx.get(f"{BACKEND}/health", timeout=5)
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


@pytest.mark.e2e
def test_filters_endpoint_returns_structure():
    """Filters endpoint must include all doc-required keys, including color and consumer_profile."""
    import httpx
    res = httpx.get(f"{BACKEND}/api/filters", timeout=5)
    assert res.status_code == 200
    data = res.json()
    required_keys = (
        "garment_type", "style", "material", "color", "pattern",
        "season", "occasion", "consumer_profile",
        "location_continent", "location_country", "location_city",
    )
    for key in required_keys:
        assert key in data, f"/api/filters is missing key: {key}"
    # Every value must be a list
    for key in required_keys:
        assert isinstance(data[key], list), f"{key} must be a list"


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
    assert "page" in data
    assert "page_size" in data


@pytest.mark.e2e
def test_filter_api_narrows_results():
    """Applying any known filter must return ≤ total images and no error."""
    import httpx
    all_res = httpx.get(f"{BACKEND}/api/images", timeout=5).json()
    total = all_res["total"]

    # Get a real filter value from the dynamic filters endpoint
    filters = httpx.get(f"{BACKEND}/api/filters", timeout=5).json()
    seasons = filters.get("season", [])
    if not seasons:
        pytest.skip("no classified images in DB to filter by season")

    season = seasons[0]
    filtered = httpx.get(f"{BACKEND}/api/images?season={season}", timeout=5).json()
    assert filtered["total"] <= total
    # Every returned item must match the filter
    for item in filtered["items"]:
        attrs = item.get("attributes") or {}
        assert season.lower() in (attrs.get("season") or "").lower()


@pytest.mark.e2e
def test_filter_api_location_hierarchy():
    """continent → country → city filters should each narrow the result set."""
    import httpx
    filters = httpx.get(f"{BACKEND}/api/filters", timeout=5).json()
    continents = filters.get("location_continent", [])
    if not continents:
        pytest.skip("no classified images with location data")

    continent = continents[0]
    continent_total = httpx.get(
        f"{BACKEND}/api/images?continent={continent}", timeout=5
    ).json()["total"]

    countries = filters.get("location_country", [])
    if countries:
        country = countries[0]
        country_total = httpx.get(
            f"{BACKEND}/api/images?continent={continent}&country={country}", timeout=5
        ).json()["total"]
        assert country_total <= continent_total


@pytest.mark.e2e
def test_annotation_api_designer_badge(test_image):
    """
    POST /api/images/{id}/annotations should create an annotation with
    is_ai_generated=False (the 'Designer Note' badge).
    """
    import httpx

    # Upload an image to get a fresh image_id (no classification needed)
    with open(test_image, "rb") as f:
        upload = httpx.post(
            f"{BACKEND}/api/images",
            files={"file": ("badge_test.jpg", f, "image/jpeg")},
            timeout=15,
        )
    assert upload.status_code == 201
    image_id = upload.json()["id"]

    # Create a designer annotation
    ann_res = httpx.post(
        f"{BACKEND}/api/images/{image_id}/annotations",
        json={"text": "Inspired by Mughal embroidery", "tags": ["heritage"], "created_by": "Priya"},
        timeout=5,
    )
    assert ann_res.status_code == 201
    ann = ann_res.json()
    assert ann["is_ai_generated"] is False,  \
        "designer annotations must have is_ai_generated=False (Designer Note badge)"
    assert ann["text"] == "Inspired by Mughal embroidery"
    assert ann["created_by"] == "Priya"

    # Verify it appears in the listing
    listed = httpx.get(f"{BACKEND}/api/images/{image_id}/annotations", timeout=5).json()
    assert any(a["id"] == ann["id"] for a in listed)


@pytest.mark.e2e
def test_annotation_delete(test_image):
    """DELETE /api/annotations/{id} must remove the annotation."""
    import httpx

    with open(test_image, "rb") as f:
        image_id = httpx.post(
            f"{BACKEND}/api/images",
            files={"file": ("del_test.jpg", f, "image/jpeg")},
            timeout=15,
        ).json()["id"]

    ann_id = httpx.post(
        f"{BACKEND}/api/images/{image_id}/annotations",
        json={"text": "temp note", "tags": [], "created_by": "Tester"},
        timeout=5,
    ).json()["id"]

    del_res = httpx.delete(f"{BACKEND}/api/annotations/{ann_id}", timeout=5)
    assert del_res.status_code == 204

    remaining = httpx.get(f"{BACKEND}/api/images/{image_id}/annotations", timeout=5).json()
    assert not any(a["id"] == ann_id for a in remaining)


@pytest.mark.e2e
def test_retry_endpoint_nonexistent_returns_404():
    import httpx
    res = httpx.post(f"{BACKEND}/api/images/does-not-exist/retry", timeout=5)
    assert res.status_code == 404


@pytest.mark.e2e
def test_pagination_response_shape():
    """Paginated list must include total, page, page_size, and items."""
    import httpx
    res = httpx.get(f"{BACKEND}/api/images?page=1&page_size=6", timeout=5).json()
    assert "total" in res
    assert res["page"] == 1
    assert res["page_size"] == 6
    assert len(res["items"]) <= 6


# ── Browser E2E via Playwright ──────────────────────────────────────────────

@pytest.mark.e2e
@pytest.mark.browser
def test_frontend_loads():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(FRONTEND, timeout=10000)
        page.wait_for_selector("text=Fashion Garment Library", timeout=8000)
        assert page.title() == "Fashion Garment Library"
        browser.close()


@pytest.mark.e2e
@pytest.mark.browser
def test_upload_and_classify_flow(test_image):
    """
    Opens the upload modal, drops a file, waits for 'Analyzing…' badge,
    then waits for the 'Done' status to confirm classification completed.
    """
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(FRONTEND, timeout=10000)

        # Open the upload modal (button reads "+ Upload")
        page.locator("button", has_text="Upload").click()
        page.wait_for_selector("text=Upload Garment Images", timeout=5000)
        page.wait_for_selector("text=Drop images or click to browse", timeout=5000)

        # Set the file on the hidden input
        page.locator('[data-testid="file-input"]').set_input_files(test_image)

        # File row should first show "Analyzing…"
        page.wait_for_selector("text=Analyzing…", timeout=15000)

        # Then transition to "Done" once classification finishes (up to 90s for API)
        page.wait_for_selector("text=Done", timeout=90000)

        browser.close()


@pytest.mark.e2e
@pytest.mark.browser
def test_search_filters_grid():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(FRONTEND, timeout=10000)

        # Type in search box
        page.fill("input[placeholder='Search garments…']", "silk")
        page.wait_for_timeout(600)  # debounce
        # Grid should update — may show items, may show empty state
        assert page.locator("text=Fashion Garment Library").count() > 0

        # Clear search
        page.fill("input[placeholder='Search garments…']", "")
        page.wait_for_timeout(400)

        browser.close()


@pytest.mark.e2e
@pytest.mark.browser
def test_filter_updates_grid():
    """
    Clicking a filter chip must update the image grid.
    The test clicks the first available chip and verifies the page still renders.
    """
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(FRONTEND, timeout=10000)
        page.wait_for_selector("text=Fashion Garment Library", timeout=8000)

        # Wait for sidebar to hydrate with filter options
        page.wait_for_timeout(1500)

        # Look for a filter chip (rounded-full buttons in the sidebar)
        chips = page.locator("aside button.rounded-full")
        if chips.count() == 0:
            pytest.skip("no filter chips visible — DB may be empty")

        chip_text = chips.first.text_content()
        chips.first.click()
        page.wait_for_timeout(600)   # debounce + fetch

        # Grid should still be rendered (no crash, no blank page)
        assert page.locator("text=Fashion Garment Library").count() > 0

        # "Clear all filters" button should now appear
        page.wait_for_selector("text=Clear all filters", timeout=3000)

        browser.close()


@pytest.mark.e2e
@pytest.mark.browser
def test_annotation_shows_designer_badge(test_image):
    """
    Upload an image, wait for it to appear in the grid, open its detail panel,
    add a designer annotation, and verify the 'Designer Note' badge is shown.
    """
    import httpx
    from playwright.sync_api import sync_playwright

    # Upload via API so we have a known image_id
    with open(test_image, "rb") as f:
        upload = httpx.post(
            f"{BACKEND}/api/images",
            files={"file": ("badge_browser_test.jpg", f, "image/jpeg")},
            timeout=15,
        )
    assert upload.status_code == 201
    image_id = upload.json()["id"]

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(FRONTEND, timeout=10000)
        page.wait_for_selector("text=Fashion Garment Library", timeout=8000)

        # Find and click the image card we just uploaded
        card_selector = f'[data-image-id="{image_id}"]'
        page.wait_for_selector(card_selector, timeout=10000)
        page.locator(card_selector).click()

        # Annotation panel should open
        page.wait_for_selector("text=Add Annotation", timeout=5000)

        # Add a designer annotation
        page.fill("input[placeholder='Your name']", "Priya")
        page.fill("textarea[placeholder='Add a note…']", "Beautiful artisan embroidery")
        page.locator("button", has_text="Add").click()

        # The new annotation should show the 'Designer Note' badge
        page.wait_for_selector("text=Designer Note", timeout=5000)
        assert page.locator("text=Designer Note").count() >= 1

        browser.close()
