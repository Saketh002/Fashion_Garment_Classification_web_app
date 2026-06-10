"""
Integration tests for the filter and search API.

Covers (per doc requirements):
- Location filter: continent → country → city
- Time filter: year, month, season
- Garment attribute filters: garment_type, style, material, color (from palette),
  occasion, pattern, consumer_profile, trend_notes
- Combined filters
- Full-text search across descriptions and annotations
- Dynamic filter values endpoint (/api/filters)
- Annotation CRUD
- Pagination
- Retry endpoint
"""
import json
import pytest

from models import Image, GarmentAttribute, Annotation


# ── Test data helper ─────────────────────────────────────────────────────────

def _add_image(db, **kw) -> Image:
    img = Image(
        filename=f"{kw.get('id', 'img')}.jpg",
        original_name=kw.get('name', 'test.jpg'),
        classification_status=kw.get('status', 'complete'),
        ai_description=kw.get('description', 'A garment.'),
    )
    db.add(img)
    db.flush()
    db.add(GarmentAttribute(
        image_id=img.id,
        garment_type=kw.get('garment_type', 'dress'),
        style=kw.get('style', 'casual'),
        material=kw.get('material', 'cotton'),
        color_palette=json.dumps(kw.get('colors', ['black'])),
        pattern=kw.get('pattern', 'solid'),
        season=kw.get('season', 'summer'),
        occasion=kw.get('occasion', 'casual'),
        consumer_profile=kw.get('consumer_profile', None),
        trend_notes=kw.get('trend_notes', None),
        location_continent=kw.get('continent', 'Europe'),
        location_country=kw.get('country', 'France'),
        location_city=kw.get('city', 'Paris'),
        year=kw.get('year', None),
        month=kw.get('month', None),
    ))
    db.commit()
    return img


# ── Basic list tests ─────────────────────────────────────────────────────────

def test_list_images_empty(client):
    res = client.get('/api/images')
    assert res.status_code == 200
    assert res.json()['total'] == 0
    assert res.json()['items'] == []


def test_list_images_returns_all(client, db):
    _add_image(db, id='a')
    _add_image(db, id='b')
    assert client.get('/api/images').json()['total'] == 2


# ── Garment attribute filters ────────────────────────────────────────────────

def test_filter_garment_type(client, db):
    _add_image(db, id='a', garment_type='blazer')
    _add_image(db, id='b', garment_type='jeans')
    res = client.get('/api/images?garment_type=blazer').json()
    assert res['total'] == 1
    assert res['items'][0]['attributes']['garment_type'] == 'blazer'


def test_filter_style(client, db):
    _add_image(db, id='a', style='bohemian')
    _add_image(db, id='b', style='minimalist')
    res = client.get('/api/images?style=bohemian').json()
    assert res['total'] == 1
    assert res['items'][0]['attributes']['style'] == 'bohemian'


def test_filter_material(client, db):
    _add_image(db, id='a', material='silk')
    _add_image(db, id='b', material='denim')
    res = client.get('/api/images?material=silk').json()
    assert res['total'] == 1
    assert res['items'][0]['attributes']['material'] == 'silk'


def test_filter_occasion(client, db):
    _add_image(db, id='a', occasion='party')
    _add_image(db, id='b', occasion='work')
    _add_image(db, id='c', occasion='casual')
    res = client.get('/api/images?occasion=party').json()
    assert res['total'] == 1
    assert res['items'][0]['attributes']['occasion'] == 'party'


def test_filter_season(client, db):
    _add_image(db, id='a', season='winter')
    _add_image(db, id='b', season='summer')
    assert client.get('/api/images?season=winter').json()['total'] == 1


def test_filter_color(client, db):
    """Color filter runs ILIKE against the JSON-encoded color_palette string."""
    _add_image(db, id='a', colors=['ivory', 'gold'])
    _add_image(db, id='b', colors=['black', 'white'])
    res = client.get('/api/images?color=ivory').json()
    assert res['total'] == 1
    palette = res['items'][0]['attributes']['color_palette']
    assert 'ivory' in palette


def test_filter_consumer_profile(client, db):
    _add_image(db, id='a', consumer_profile='women 25-40')
    _add_image(db, id='b', consumer_profile='men 18-30')
    res = client.get('/api/images?consumer_profile=women').json()
    assert res['total'] == 1
    assert 'women' in res['items'][0]['attributes']['consumer_profile'].lower()


def test_filter_trend_notes(client, db):
    """trend_notes is searched with ILIKE — partial substring should match."""
    _add_image(db, id='a', trend_notes='Artisan embroidery trending SS2025')
    _add_image(db, id='b', trend_notes='Minimalist clean lines')
    res = client.get('/api/images?trend_notes=artisan').json()
    assert res['total'] == 1


def test_filter_pattern(client, db):
    _add_image(db, id='a', pattern='floral')
    _add_image(db, id='b', pattern='striped')
    assert client.get('/api/images?pattern=floral').json()['total'] == 1


# ── Location filters: continent → country → city ─────────────────────────────

def test_filter_continent(client, db):
    _add_image(db, id='a', continent='Europe')
    _add_image(db, id='b', continent='Asia')
    res = client.get('/api/images?continent=Asia').json()
    assert res['total'] == 1
    assert res['items'][0]['attributes']['location_continent'] == 'Asia'


def test_filter_country(client, db):
    _add_image(db, id='a', country='France')
    _add_image(db, id='b', country='Japan')
    assert client.get('/api/images?country=Japan').json()['total'] == 1


def test_filter_city(client, db):
    """City is the most granular location filter — doc requires continent→country→city."""
    _add_image(db, id='a', city='Paris', country='France', continent='Europe')
    _add_image(db, id='b', city='Tokyo', country='Japan', continent='Asia')
    _add_image(db, id='c', city='Milan', country='Italy', continent='Europe')
    res = client.get('/api/images?city=Tokyo').json()
    assert res['total'] == 1
    assert res['items'][0]['attributes']['location_city'] == 'Tokyo'


def test_filter_city_with_country(client, db):
    """Combining city + country should return only the matching image."""
    _add_image(db, id='a', city='Rome', country='Italy', continent='Europe')
    _add_image(db, id='b', city='Rome', country='USA', continent='Americas')   # hypothetical
    res = client.get('/api/images?city=Rome&country=Italy').json()
    assert res['total'] == 1
    assert res['items'][0]['attributes']['location_country'] == 'Italy'


# ── Time filters: year, month, season ────────────────────────────────────────

def test_filter_year(client, db):
    _add_image(db, id='a', year=2023)
    _add_image(db, id='b', year=2024)
    _add_image(db, id='c', year=2023)
    res = client.get('/api/images?year=2023').json()
    assert res['total'] == 2


def test_filter_month(client, db):
    _add_image(db, id='a', month=3)   # March
    _add_image(db, id='b', month=6)   # June
    res = client.get('/api/images?month=3').json()
    assert res['total'] == 1


def test_filter_year_and_month_combined(client, db):
    _add_image(db, id='a', year=2024, month=1)
    _add_image(db, id='b', year=2024, month=7)
    _add_image(db, id='c', year=2023, month=1)
    res = client.get('/api/images?year=2024&month=1').json()
    assert res['total'] == 1


# ── Combined garment attribute filters ───────────────────────────────────────

def test_filter_combined(client, db):
    _add_image(db, id='a', garment_type='coat', season='winter')
    _add_image(db, id='b', garment_type='dress', season='winter')
    _add_image(db, id='c', garment_type='coat', season='summer')
    assert client.get('/api/images?garment_type=coat&season=winter').json()['total'] == 1


def test_filter_combined_garment_and_location(client, db):
    _add_image(db, id='a', garment_type='kimono', continent='Asia', country='Japan')
    _add_image(db, id='b', garment_type='kimono', continent='Europe', country='France')
    _add_image(db, id='c', garment_type='blazer', continent='Asia', country='Japan')
    res = client.get('/api/images?garment_type=kimono&country=Japan').json()
    assert res['total'] == 1


# ── Full-text search across descriptions and annotations ─────────────────────

def test_search_description(client, db):
    _add_image(db, id='a', description='Embroidered silk blouse with floral collar')
    _add_image(db, id='b', description='Plain denim jeans')
    assert client.get('/api/images?q=embroidered').json()['total'] == 1


def test_search_annotation_text(client, db):
    img = _add_image(db, id='a')
    db.add(Annotation(
        image_id=img.id, text='vintage market find from Tokyo',
        tags='[]', is_ai_generated=False, created_by='Designer',
    ))
    db.commit()
    assert client.get('/api/images?q=Tokyo').json()['total'] == 1


def test_search_across_garment_attributes(client, db):
    """Search should find matches in garment_type, style, and occasion fields."""
    _add_image(db, id='a', garment_type='lehenga', style='traditional', occasion='wedding')
    _add_image(db, id='b', garment_type='suit', style='formal', occasion='work')
    res = client.get('/api/images?q=wedding').json()
    assert res['total'] == 1


def test_search_no_match(client, db):
    _add_image(db, id='a', description='Casual summer dress')
    assert client.get('/api/images?q=wintercoat').json()['total'] == 0


# ── Dynamic filter values endpoint ──────────────────────────────────────────

def test_get_filters_endpoint(client, db):
    _add_image(db, id='a', garment_type='blazer', season='autumn', continent='Asia')
    res = client.get('/api/filters')
    assert res.status_code == 200
    data = res.json()
    assert 'blazer' in data['garment_type']
    assert 'autumn' in data['season']
    assert 'Asia' in data['location_continent']


def test_get_filters_returns_color_and_consumer_profile(client, db):
    """Filters endpoint must return color and consumer_profile (added per doc requirements)."""
    _add_image(
        db, id='a',
        colors=['ivory', 'gold'],
        consumer_profile='young women 20-35',
    )
    res = client.get('/api/filters')
    assert res.status_code == 200
    data = res.json()
    assert 'color' in data, "filters endpoint must include 'color' key"
    assert 'consumer_profile' in data, "filters endpoint must include 'consumer_profile' key"
    assert 'ivory' in data['color']
    assert 'gold' in data['color']
    assert any('women' in cp.lower() for cp in data['consumer_profile'])


def test_get_filters_returns_all_required_keys(client, db):
    """All filter categories from the doc must be present in the response."""
    res = client.get('/api/filters')
    assert res.status_code == 200
    data = res.json()
    required = [
        'garment_type', 'style', 'material', 'color', 'pattern',
        'season', 'occasion', 'consumer_profile',
        'location_continent', 'location_country', 'location_city',
    ]
    for key in required:
        assert key in data, f"missing key: {key}"


# ── Pagination ───────────────────────────────────────────────────────────────

def test_pagination_page_size(client, db):
    for i in range(5):
        _add_image(db, id=str(i))
    res = client.get('/api/images?page=1&page_size=2').json()
    assert len(res['items']) == 2
    assert res['total'] == 5
    assert res['page'] == 1
    assert res['page_size'] == 2


def test_pagination_second_page(client, db):
    for i in range(5):
        _add_image(db, id=str(i))
    page2 = client.get('/api/images?page=2&page_size=2').json()
    assert len(page2['items']) == 2
    page1 = client.get('/api/images?page=1&page_size=2').json()
    ids_p1 = {item['id'] for item in page1['items']}
    ids_p2 = {item['id'] for item in page2['items']}
    assert ids_p1.isdisjoint(ids_p2), "pages must not overlap"


def test_pagination_last_page_partial(client, db):
    for i in range(5):
        _add_image(db, id=str(i))
    page3 = client.get('/api/images?page=3&page_size=2').json()
    assert len(page3['items']) == 1   # 5 items / page_size=2 → page 3 has 1 item


# ── Annotation CRUD ──────────────────────────────────────────────────────────

def test_annotation_crud(client, db):
    img = _add_image(db, id='a')
    # Create
    res = client.post(
        f'/api/images/{img.id}/annotations',
        json={'text': 'Great find', 'tags': ['retro'], 'created_by': 'Alice'},
    )
    assert res.status_code == 201
    ann_id = res.json()['id']
    assert res.json()['is_ai_generated'] is False

    # List
    listed = client.get(f'/api/images/{img.id}/annotations').json()
    assert len(listed) == 1

    # Delete
    assert client.delete(f'/api/annotations/{ann_id}').status_code == 204
    assert client.get(f'/api/images/{img.id}/annotations').json() == []


def test_annotation_is_ai_generated_false_for_designer(client, db):
    """Designer annotations must always have is_ai_generated=False."""
    img = _add_image(db, id='a')
    res = client.post(
        f'/api/images/{img.id}/annotations',
        json={'text': 'Inspired by Mughal motifs', 'tags': ['heritage'], 'created_by': 'Priya'},
    )
    assert res.json()['is_ai_generated'] is False
    assert res.json()['created_by'] == 'Priya'


# ── Retry endpoint ───────────────────────────────────────────────────────────

def test_retry_endpoint_resets_failed_image(client, db):
    """Retry must flip status to 'pending' and delete stale attributes."""
    img = _add_image(db, id='a')
    # Manually mark as failed so we can test the retry path
    img_row = db.query(Image).filter_by(id=img.id).first()
    img_row.classification_status = 'failed'
    db.commit()

    # Create the upload file so the endpoint doesn't 404 on the file check
    import os
    from PIL import Image as PILImage
    upload_dir = os.path.join(
        os.path.dirname(__file__), '../app/backend/uploads'
    )
    os.makedirs(upload_dir, exist_ok=True)
    dummy_path = os.path.join(upload_dir, img.filename)
    PILImage.new("RGB", (10, 10)).save(dummy_path)

    try:
        res = client.post(f'/api/images/{img.id}/retry')
        assert res.status_code == 202
        assert res.json()['classification_status'] == 'pending'
    finally:
        if os.path.exists(dummy_path):
            os.remove(dummy_path)


def test_retry_complete_image_returns_400(client, db):
    """Retrying an already-complete image should return 400."""
    img = _add_image(db, id='a')
    res = client.post(f'/api/images/{img.id}/retry')
    assert res.status_code == 400


def test_retry_nonexistent_image_returns_404(client, db):
    res = client.post('/api/images/nonexistent-id/retry')
    assert res.status_code == 404
