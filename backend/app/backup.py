"""Copia notturna del database (flask --app wsgi backup-db)."""
import sqlite3
from pathlib import Path


def backup_database(folder=None, keep=None):
    """Copia coerente dell'intero database SQLite (anche mentre l'app lavora) in un file con data e ora. Tiene le
    ultime `keep` copie. Restituisce (file creato, copie cancellate). Con un altro database (Postgres) si usa pg_dump."""
    from datetime import datetime

    from flask import current_app

    uri = current_app.config["SQLALCHEMY_DATABASE_URI"]
    if not uri.startswith("sqlite:///"):
        raise RuntimeError("Questo comando copia solo SQLite: con Postgres usa pg_dump")
    source = Path(uri.removeprefix("sqlite:///"))
    folder = Path(folder or current_app.config["BACKUP_DIR"] or Path(current_app.instance_path) / "backup")
    folder.mkdir(parents=True, exist_ok=True)
    folder.chmod(0o700)  # dentro ci sono le password (cifrate) di tutti
    target = folder / f"fanta-{datetime.now():%Y%m%d-%H%M%S}.db"
    src, dst = sqlite3.connect(source), sqlite3.connect(target)
    try:
        src.backup(dst)  # API di SQLite: copia consistente anche con scritture in corso
    finally:
        dst.close()
        src.close()
    target.chmod(0o600)
    old = sorted(folder.glob("fanta-*.db"))[: -max(1, keep or current_app.config["BACKUP_KEEP"])]
    for f in old:
        f.unlink()
    return target, len(old)
