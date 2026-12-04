"""Onde ficam os arquivos, rodando pelo código ou pela versão compilada."""

import os
import sys
from pathlib import Path

FROZEN = bool(getattr(sys, "frozen", False))
BACKEND = Path(__file__).resolve().parents[1]
ROOT = BACKEND.parent


def user_data_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_DATA_HOME")
    return (Path(base) if base else Path.home() / ".local" / "share") / "bocoFinances"


def bundled(compiled: str, source: Path) -> Path:
    """Arquivo que acompanha o programa."""
    return Path(sys._MEIPASS) / compiled if FROZEN else source


# na versão compilada, o banco e o .env não podem ficar dentro do programa
ENV_FILE = (user_data_dir() if FROZEN else ROOT) / ".env"
DATABASE_FILE = (user_data_dir() if FROZEN else BACKEND) / "bocofinances.db"
FRONTEND_DIST = bundled("frontend_dist", ROOT / "frontend" / "dist")
MIGRATIONS = bundled("alembic", BACKEND / "alembic")
