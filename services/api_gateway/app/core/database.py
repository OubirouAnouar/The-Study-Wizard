from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache

from sqlalchemy import URL, Engine, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from .config import Settings


def connection_url(settings: Settings) -> URL:
    if settings.database_url:
        url = make_url(settings.database_url.get_secret_value())
        if url.drivername != "postgresql+psycopg":
            raise ValueError("DATABASE_URL doit utiliser postgresql+psycopg.")
        return url
    return URL.create(
        "postgresql+psycopg", username=settings.postgres_user,
        password=settings.postgres_password.get_secret_value() if settings.postgres_password else None,
        host=settings.postgres_host, port=settings.postgres_port, database=settings.postgres_db,
    )


@lru_cache
def database_engine() -> Engine:
    return create_engine(connection_url(Settings()), pool_pre_ping=True,
                         connect_args={"connect_timeout": 3}, hide_parameters=True)


@contextmanager
def transaction(engine: Engine | None = None) -> Iterator[Session]:
    with Session(engine or database_engine(), expire_on_commit=False) as session:
        with session.begin():
            yield session


def database_available(engine: Engine | None = None) -> bool:
    try:
        with transaction(engine) as session:
            return session.scalar(text("SELECT 1")) == 1
    except SQLAlchemyError:
        return False


if __name__ == "__main__":
    available = database_available()
    print("PostgreSQL:", "up" if available else "down")
    raise SystemExit(0 if available else 1)
