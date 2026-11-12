def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["cars_loaded"] == 7


def test_popular_endpoint(client):
    response = client.get("/recommendations/popular", params={"limit": 3, "body_type": "SUV"})
    body = response.json()
    assert response.status_code == 200
    assert body["strategy"] == "popular"
    assert body["count"] == len(body["items"]) <= 3


def test_similar_endpoint(client):
    response = client.get("/recommendations/similar/V1")
    assert response.status_code == 200
    assert all(car["body_type"] == "SUV" for car in response.json()["items"])


def test_unknown_car_returns_404(client):
    assert client.get("/cars/NOPE").status_code == 404
    assert client.get("/recommendations/similar/NOPE").status_code == 404


def test_limit_validation(client):
    assert client.get("/recommendations/popular", params={"limit": 0}).status_code == 422
