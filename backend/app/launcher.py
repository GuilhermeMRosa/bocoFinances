"""Abre o app com um só processo: prepara o banco, sobe o servidor e abre o navegador.

Rodar: python -m app.launcher
"""

import argparse
import datetime as dt
import socket
import sqlite3
import threading
import webbrowser
from contextlib import closing
from pathlib import Path

import uvicorn
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine

from alembic import command
from app.config import settings
from app.paths import FRONTEND_DIST, MIGRATIONS

HOST = "127.0.0.1"  # só esta máquina: o app não tem senha


def prepare_database(path: Path) -> Path | None:
    """Atualiza o banco. Se ele já tinha dados, copia antes e devolve o caminho da cópia."""
    path.parent.mkdir(parents=True, exist_ok=True)
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS).replace("%", "%%"))
    engine = create_engine(f"sqlite:///{path.as_posix()}")
    with engine.connect() as connection:
        current = MigrationContext.configure(connection).get_current_revision()
    engine.dispose()
    if current == ScriptDirectory.from_config(config).get_current_head():
        return None
    backup = None
    if current is not None:
        backup = path.with_name(f"{path.stem}.antes-{dt.datetime.now():%Y%m%d-%H%M%S}.db")
        with closing(sqlite3.connect(path)) as source, closing(sqlite3.connect(backup)) as copy:
            source.backup(copy)
    command.upgrade(config, "head")
    return backup


def free_port(first: int) -> int:
    for port in range(first, first + 20):
        with socket.socket() as probe:
            try:
                probe.bind((HOST, port))
            except OSError:
                continue
        return port
    raise SystemExit(f"nenhuma porta livre a partir de {first}")


def main() -> None:
    parser = argparse.ArgumentParser(description="bocoFinances")
    parser.add_argument("--porta", type=int, default=8000)
    parser.add_argument("--sem-navegador", action="store_true")
    options = parser.parse_args()

    if not (FRONTEND_DIST / "index.html").is_file():
        raise SystemExit("o site não está compilado: rode npm run build na pasta frontend")
    backup = prepare_database(settings.database_path)
    if backup:
        print(f"Banco atualizado. Cópia anterior em {backup}")

    from app.main import app

    port = free_port(options.porta)
    url = f"http://{HOST}:{port}"
    print(f"bocoFinances em {url} (Ctrl+C para fechar)\nDados em {settings.database_path}")
    if not options.sem_navegador:
        threading.Timer(1.5, webbrowser.open, [url]).start()
    uvicorn.run(app, host=HOST, port=port, log_level="warning")


if __name__ == "__main__":
    main()
