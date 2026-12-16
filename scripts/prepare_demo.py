"""Depuis la racine : python scripts/prepare_demo.py config | accounts."""
import argparse
import json
from pathlib import Path
import re
import secrets
import shutil
import subprocess


def configure():
    path = Path(".env")
    if not path.exists():
        shutil.copyfile(".env.example", path)
    config = path.read_text(encoding="utf-8-sig")
    for key in ("FINAL_DB_PASSWORD", "FINAL_JWT_SECRET"):
        match = re.search(rf"(?m)^{key}=(.*)$", config)
        if match and match[1].strip():
            continue
        if match:
            raise SystemExit(f"Retirer la ligne vide {key} dans .env puis relancer.")
        with path.open("a", encoding="utf-8") as file:
            file.write(f"\n{key}={secrets.token_urlsafe(48)}\n")
    print("Configuration privée de démonstration prête.")


def accounts():
    path = Path(".env.demo-accounts")
    if not path.exists():
        with path.open("x", encoding="utf-8") as file:
            for role in ("ADMIN", "STUDENT"):
                file.write(f"{role}_EMAIL=demo-{role.lower()}@studywizard.example.org\n")
                file.write(f"{role}_PASSWORD={secrets.token_urlsafe(24)}\n")
    credentials = dict(line.split("=", 1) for line in path.read_text(encoding="utf-8").splitlines())
    provision = """
import json, sys
from sqlalchemy import select
from services.api_gateway.app.models.entities import User
from services.api_gateway.app.core.database import transaction
from services.api_gateway.app.core.security import passwords
values = json.load(sys.stdin)
with transaction() as session:
    for role in ('ADMIN', 'STUDENT'):
        email, password = values[role+'_EMAIL'], values[role+'_PASSWORD']
        user = session.scalar(select(User).where(User.email == email))
        if user is None:
            session.add(User(role=role, email=email, name='Demo '+role, password_hash=passwords.hash(password)))
        elif user.role != role or not passwords.verify(password, user.password_hash):
            raise SystemExit('Compte existant différent. Identifiants préservés.')
"""
    subprocess.run(["docker", "compose", "exec", "-T", "gateway", "python", "-c", provision],
                   input=json.dumps(credentials), text=True, check=True)
    print("Comptes prêts. Les identifiants sont dans le fichier privé .env.demo-accounts.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["config", "accounts"])
    args = parser.parse_args()
    if args.action == "config":
        configure()
    else:
        accounts()
