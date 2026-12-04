"""Serve o site já compilado, quando ele existe."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles


def mount_frontend(app: FastAPI, directory: Path) -> bool:
    """Precisa ser chamado depois das rotas da API. A navegação usa #, sem rotas extras."""
    if not (directory / "index.html").is_file():
        return False
    app.mount("/", StaticFiles(directory=directory, html=True), name="site")
    return True
