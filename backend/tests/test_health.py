from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core.config import Settings, get_settings
from app.main import app

client = TestClient(app)


def _override(key: str | None) -> None:
    app.dependency_overrides[get_settings] = lambda: Settings(
        _env_file=None, gemini_api_key=SecretStr(key) if key else None
    )


def teardown_function() -> None:
    app.dependency_overrides.clear()


def test_health_without_key() -> None:
    _override(None)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": "0.1.0", "llm_configured": False}


def test_health_with_key_never_exposes_it() -> None:
    _override("fake-key-for-test")
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["llm_configured"] is True
    assert "fake-key-for-test" not in response.text


def test_relative_paths_in_env_are_relative_to_backend() -> None:
    from app.core.config import BACKEND_DIR

    settings = Settings(_env_file=None, sqlite_path="storage/sqlite/x.db", chroma_dir=BACKEND_DIR / "abs")
    assert settings.sqlite_path == BACKEND_DIR / "storage" / "sqlite" / "x.db"
    assert settings.chroma_dir == BACKEND_DIR / "abs"


def test_cors_origins_come_from_settings() -> None:
    assert Settings(_env_file=None).cors_origin_list == []  # closed by default
    settings = Settings(_env_file=None, cors_origins="http://localhost:3000, http://192.168.1.5:8000,")
    assert settings.cors_origin_list == ["http://localhost:3000", "http://192.168.1.5:8000"]
    # with no CORS_ORIGINS a browser page on another origin gets no permission
    response = client.options(
        "/health", headers={"Origin": "http://example.com", "Access-Control-Request-Method": "GET"}
    )
    assert "access-control-allow-origin" not in response.headers
