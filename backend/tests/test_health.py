from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app import __version__
from app.core.database import get_db
from app.main import app


def test_health_ok(client: TestClient) -> None:
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json() == {
        "status": "ok",
        "database": "ok",
        "version": __version__,
        "environment": "development",
    }


def test_health_reports_database_outage_with_503() -> None:
    class BrokenSession:
        def execute(self, *args, **kwargs):
            raise OperationalError("SELECT 1", {}, Exception("db down"))

    def broken_db():
        yield BrokenSession()

    app.dependency_overrides[get_db] = broken_db
    try:
        res = TestClient(app).get("/api/health")
    finally:
        app.dependency_overrides.clear()
    assert res.status_code == 503
    assert res.json()["status"] == "degraded"
    assert res.json()["database"] == "unavailable"
