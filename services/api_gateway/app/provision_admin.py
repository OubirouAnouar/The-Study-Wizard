"""Provisionnement local du compte universitaire par l'opérateur PostgreSQL."""

import getpass
import re
import sys
import warnings

from pwdlib import PasswordHash
from sqlalchemy.exc import IntegrityError

from .core.database import transaction
from .models.entities import User


def main() -> int:
    if not sys.stdin.isatty():
        raise SystemExit("Un terminal interactif est requis.")
    email = input("Email ADMIN : ").strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise SystemExit("Adresse email invalide.")
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        password = getpass.getpass("Mot de passe ADMIN (12 caractères minimum) : ")
        if len(password) < 12 or password != getpass.getpass("Confirmer : "):
            raise SystemExit("Mot de passe trop court ou confirmation différente.")
    digest = PasswordHash.recommended().hash(password)
    try:
        with transaction() as session:
            session.add(User(email=email, role="ADMIN", password_hash=digest))
    except IntegrityError as exc:
        if exc.orig.diag.constraint_name == "uq_users_email":
            raise SystemExit("Cette adresse est déjà utilisée.") from None
        raise
    print("Compte ADMIN créé.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
