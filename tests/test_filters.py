import json
import pytest

from models import Image, GarmentAttribute, Annotation


def _add_image(db, **kw) -> Image:
    img = Image(
        filename=f"{kw.get('id', 'img')}.jpg",
        original_name=kw.get('name', 'test.jpg'),
        classification_status='complete',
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
        location_continent=kw.get('continent', 'Europe'),
        location_country=kw.get('country', 'France'),
        location_city=kw.get('city', 'Paris'),
    ))
    db.commit()
    return img


def test_list_images_empty(client):
    res = client.get('/api/images')
    assert res.status_code == 200
    assert res.json()['total'] == 0
    assert res.json()['items'] == []


def test_list_images_returns_all(client, db):
    _add_image(db, id='a')
    _add_image(db, id='b')
    assert client.get('/api/images').json()['total'] == 2


def test_filter_garment_type(client, db):
    _add_image(db, id='a', garment_type='blazer')
    _add_image(db, id='b', garment_type='jeans')
    res = client.get('/api/images?garment_type=blazer').json()
    assert res['total'] == 1
    assert res['items'][0]['attributes']['garment_type'] == 'blazer'


def test_filter_season(client, db):
    _add_image(db, id='a', season='winter')
    _add_image(db, id='b', season='summer')
    assert client.get('/api/images?season=winter').json()['total'] == 1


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


def test_filter_combined(client, db):
    _add_image(db, id='a', garment_type='coat', season='winter')
    _add_image(db, id='b', garment_type='dress', season='winter')
    _add_image(db, id='c', garment_type='coat', season='summer')
    assert client.get('/api/images?garment_type=coat&season=winter').json()['total'] == 1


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


def test_search_no_match(client, db):
    _add_image(db, id='a', description='Casual summer dress')
    assert client.get('/api/images?q=wintercoat').json()['total'] == 0


def test_get_filters_endpoint(client, db):
    _add_image(db, id='a', garment_type='blazer', season='autumn', continent='Asia')
    res = client.get('/api/filters')
    assert res.status_code == 200
    data = res.json()
    assert 'blazer' in data['garment_type']
    assert 'autumn' in data['season']
    assert 'Asia' in data['location_continent']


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
