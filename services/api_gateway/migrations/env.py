from alembic import context
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

from app.core.config import Settings
from app.core.database import connection_url
from app.models.entities import Base


def run(connection):
    context.configure(connection=connection, target_metadata=Base.metadata, compare_server_default=True)
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    context.configure(url=connection_url(Settings()), target_metadata=Base.metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
elif context.config.attributes.get("connection") is not None:
    run(context.config.attributes["connection"])
else:
    engine = create_engine(connection_url(Settings()), poolclass=NullPool,
                           connect_args={"connect_timeout": 3}, hide_parameters=True)
    with engine.connect() as db_connection:
        run(db_connection)
    engine.dispose()
