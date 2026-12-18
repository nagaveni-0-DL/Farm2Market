from backend.app import app


def test_health():
    with app.test_client() as client:
        response = client.get("/api/health")

    assert response.status_code == 200
    assert response.is_json
    assert response.get_json() == {"status": "ok", "project": "Farm2Market"}
