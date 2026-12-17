import httpx
import pytest

from app.service import normalize


def test_first_valid(sample):
    books, counts = normalize([None, *sample["docs"]])
    assert counts.model_dump() == dict(received=4, accepted=1, invalid=2, duplicate_in_batch=1)
    assert books[0].authors == ["Lee, M.", "A. Roy"]
    assert books[0].work_id == "OL1W"
    assert books[0].title == "O'Brien's Atlas; --"


@pytest.mark.parametrize("change", [
    {"key": "OL1M"}, {"title": " "}, {"title": "x"*501}, {"title": "a\rb"},
    {"author_name": [""]}, {"author_name": "x"}, {"author_name": ["\x1b"]},
    {"first_publish_year": True}, {"first_publish_year": "1980"},
    {"first_publish_year": 0}, {"first_publish_year": 9999},
])
def test_invalid(change, sample):
    books, summary = normalize([sample["docs"][0] | change, sample["docs"][1]])
    assert summary.invalid == 1
    assert books[0].title == "Later duplicate"


@pytest.mark.parametrize("docs,status", [([], 200), ([None, {}], 502)])
def test_no_works(server, docs, status):
    with server(lambda r: httpx.Response(200, json={"docs": docs})) as api:
        response = api.post("/books/import", json={"query":"x"})
        assert response.status_code == status
        if status == 200:
            assert sum(response.json().values()) == 0
        assert api.get("/books").json()["total"] == 0
