from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.web import mount_frontend


def test_serve_o_site_compilado_sem_esconder_a_api(tmp_path):
    app = FastAPI()

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    assert mount_frontend(app, tmp_path) is False
    (tmp_path / "index.html").write_text("<p>site</p>", encoding="utf-8")
    assert mount_frontend(app, tmp_path) is True

    client = TestClient(app)
    assert client.get("/").text == "<p>site</p>"
    assert client.get("/api/health").json() == {"status": "ok"}
    assert client.get("/api/nao-existe").status_code == 404
    assert client.get("/%2e%2e/%2e%2e/segredo").status_code == 404
