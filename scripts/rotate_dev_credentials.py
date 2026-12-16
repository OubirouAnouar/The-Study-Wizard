"""Rotation locale de l'ancienne pile, depuis la racine avec le Python Gateway."""
import os
from pathlib import Path
import re
import secrets

from dotenv import dotenv_values
import psycopg


def rotate():
    path = Path(".env")
    pending = Path(".env.rotation-pending")
    values = dotenv_values(path)
    if values.get("DATABASE_URL") or os.getenv("DATABASE_URL"):
        raise SystemExit("DATABASE_URL surchargée. Utiliser la procédure manuelle pour cette installation.")
    params = dict(host=values.get("POSTGRES_HOST", "127.0.0.1"), port=values.get("POSTGRES_PORT", "5432"),
                  dbname=values.get("POSTGRES_DB", "the_study_wizard"), user=values["POSTGRES_USER"],
                  connect_timeout=5)
    if params["host"] not in ("127.0.0.1", "localhost"):
        raise SystemExit("Cette procédure concerne PostgreSQL sur la boucle locale.")
    old = values["POSTGRES_PASSWORD"]
    new = secrets.token_urlsafe(48)
    content = path.read_text(encoding="utf-8-sig")
    for key, value in (("POSTGRES_PASSWORD", new), ("JWT_SECRET", secrets.token_urlsafe(64))):
        content, count = re.subn(rf"(?m)^{key}=.*$", f"{key}={value}", content)
        if count != 1:
            raise SystemExit(f"Vérifier la définition unique de {key} dans .env.")
    with psycopg.connect(**params, password=old, autocommit=True) as conn:
        with pending.open("x", encoding="utf-8") as backup:
            backup.write(content)
        # libpq chiffre le mot de passe côté client avant de modifier le rôle.
        changed = False
        try:
            conn.pgconn.change_password(params["user"].encode(), new.encode())
            changed = True
            with psycopg.connect(**params, password=new) as verify:
                assert verify.execute("select version_num from alembic_version").fetchone() == ("0004",)
            try:
                with psycopg.connect(**params, password=old):
                    raise RuntimeError("L’ancien identifiant est toujours accepté.")
            except psycopg.OperationalError as exc:
                if "password authentication failed" not in str(exc).lower():
                    raise
            os.replace(pending, path)
        except Exception:
            if changed:
                conn.pgconn.change_password(params["user"].encode(), old.encode())
            pending.unlink(missing_ok=True)
            raise
    print("PostgreSQL 0004 accessible avec le nouveau secret. Ancien secret refusé. JWT renouvelé.")


if __name__ == "__main__":
    try:
        rotate()
    except Exception as exc:
        raise SystemExit(f"Rotation interrompue ({type(exc).__name__}). Vérifier le fichier privé de reprise.") from None
