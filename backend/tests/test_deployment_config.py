"""Validation tests for FactoryMind deployment and container configuration."""

from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]


def _load_compose_text() -> str:
    compose_path = ROOT_DIR / "docker-compose.yml"
    assert compose_path.exists(), "docker-compose.yml must exist at repository root"
    return compose_path.read_text(encoding="utf-8")


def test_docker_compose_has_healthchecks_and_restart_policies():
    text = _load_compose_text()
    try:
        import yaml

        data = yaml.safe_load(text)
        services = data["services"]
        assert set(["postgres", "backend", "frontend"]).issubset(services.keys())
        for svc_name in ("postgres", "backend", "frontend"):
            svc = services[svc_name]
            assert svc.get("restart") == "unless-stopped", f"{svc_name} missing restart policy"
            assert "healthcheck" in svc, f"{svc_name} missing healthcheck"
        assert services["backend"]["depends_on"]["postgres"]["condition"] == "service_healthy"
        assert services["frontend"]["depends_on"]["backend"]["condition"] == "service_healthy"
    except ImportError:
        assert text.count("restart: unless-stopped") >= 3
        assert text.count("healthcheck:") >= 3
        assert text.count("condition: service_healthy") >= 2
        assert "http://127.0.0.1:8000/health" in text


def test_dockerfiles_define_healthcheck_and_non_empty_cmd():
    backend_df = (ROOT_DIR / "backend" / "Dockerfile").read_text(encoding="utf-8")
    frontend_df = (ROOT_DIR / "frontend" / "Dockerfile").read_text(encoding="utf-8")

    assert "HEALTHCHECK " in backend_df
    assert "/health" in backend_df
    assert "EXPOSE 8000" in backend_df
    assert "alembic upgrade head" in backend_df

    assert "HEALTHCHECK " in frontend_df
    assert "EXPOSE 80" in frontend_df
    assert "nginx" in frontend_df
