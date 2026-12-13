from pathlib import Path
from uuid import uuid4

from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import create_engine, text

from services.api_gateway.app.core.config import Settings
from services.api_gateway.app.core.database import connection_url


@pytest.fixture(scope="session")
def db():
    """Chaque exécution possède sa base, y compris en cas de tests concurrents."""
    url = connection_url(Settings())
    name = f"study_wizard_test_{uuid4().hex}"
    admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    engine = create_engine(url.set(database=name))
    try:
        with admin.connect() as conn:
            conn.exec_driver_sql(f'CREATE DATABASE "{name}"')
        try:
            config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
            with engine.begin() as conn:
                assert conn.scalar(text("SELECT current_database()")) == name
                config.attributes["connection"] = conn
                command.upgrade(config, "0001")
                # Parcours complet au format précédent, sans utiliser les modèles 0002.
                conn.exec_driver_sql("""
                    WITH u AS (INSERT INTO users VALUES (gen_random_uuid(),'legacy@example.test','hash')
                               RETURNING user_id),
                    c AS (INSERT INTO courses (course_id,user_id,name) SELECT gen_random_uuid(),user_id,'Cours' FROM u
                          RETURNING course_id),
                    d AS (INSERT INTO documents (document_id,course_id,filename,storage_key)
                          SELECT gen_random_uuid(),course_id,'ancien.pdf','legacy' FROM c RETURNING *),
                    v AS (INSERT INTO conversations (conversation_id,course_id,title)
                          SELECT gen_random_uuid(),course_id,'Historique' FROM c RETURNING *),
                    m AS (INSERT INTO messages (message_id,conversation_id,course_id,position,role,text,outcome)
                          SELECT gen_random_uuid(),conversation_id,course_id,1,'assistant','Texte','answered' FROM v
                          RETURNING *)
                    INSERT INTO citations (citation_id,message_id,course_id,document_id,chunk_id,page_number)
                    SELECT gen_random_uuid(),m.message_id,m.course_id,d.document_id,gen_random_uuid(),2 FROM m,d
                """)
                command.upgrade(config, "head")
            yield engine
        finally:
            engine.dispose()
            with admin.connect() as conn:
                conn.exec_driver_sql(f'DROP DATABASE "{name}"')
    finally:
        admin.dispose()
