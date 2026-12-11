from pathlib import Path
import socket
from uuid import uuid4

from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.exc import IntegrityError

from services.api_gateway.app.core.config import Settings
from services.api_gateway.app.core.database import connection_url, database_available, transaction
from services.api_gateway.app.models.entities import (
    Base, Citation, Conversation, Course, Document, Message, User,
)
from services.api_gateway.app.repositories.documents import (
    documents_for_course, revoke_university_document, searchable_documents, visible_documents,
)
from services.api_gateway.app.repositories.conversations import student_conversations


@pytest.fixture(scope="module")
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


def test_migration_and_connection(db):
    assert database_available(db)
    with transaction(db) as session:
        assert session.scalar(text("SELECT version_num FROM alembic_version")) == "0002"
    catalog = inspect(db)
    assert set(catalog.get_table_names()) == set(Base.metadata.tables) | {"alembic_version"}
    for table in Base.metadata.sorted_tables:
        assert {c["name"] for c in catalog.get_columns(table.name)} == set(table.columns.keys())
        assert catalog.get_pk_constraint(table.name)["constrained_columns"] == list(table.primary_key.columns.keys())
        assert {c["name"] for c in catalog.get_foreign_keys(table.name)} == {
            c.name for c in table.foreign_key_constraints
        }


def test_rollback_on_duplicate_email(db):
    email = "duplicate@example.test"
    with pytest.raises(IntegrityError):
        with transaction(db) as session:
            session.add_all([User(email=email, password_hash="test") for _ in range(2)])
    with transaction(db) as session:
        assert session.scalar(select(User).where(User.email == email)) is None
    assert db.pool.checkedout() == 0


@pytest.fixture
def records(db):
    with transaction(db) as session:
        course = Course(name="Systèmes", owner=User(email=f"{uuid4()}@example.test", password_hash="test"))
        doc = Document(course=course, filename="cours.pdf", storage_key=str(uuid4()))
        chat = Conversation(course=course, title="Cours")
        answer = Message(conversation=chat, position=1, role="assistant", text="Exemple", outcome="answered")
        cite = Citation(message=answer, document=doc, chunk_id=uuid4(), page_number=2)
        session.add(cite)
        session.flush()
        return answer.message_id, doc.document_id


def test_relationships(db, records):
    with transaction(db) as session:
        answer = session.get(Message, records[0])
        citation, = answer.citations
        assert answer.conversation.messages == [answer]
        assert citation.document.document_id == records[1]
        assert citation.document.course is answer.conversation.course
        assert citation.document.course.owner.courses == [citation.document.course]


def test_documents_scoped_to_owner(db, records):
    with transaction(db) as session:
        doc = session.get(Document, records[1])
        other = User(email=f"{uuid4()}@example.test", password_hash="test")
        session.add(other)
        session.flush()
        assert session.scalars(documents_for_course(other.user_id, doc.course_id)).all() == []
        assert session.scalars(documents_for_course(doc.course.user_id, doc.course_id)).all() == [doc]


def test_cross_owner_citation_rejected(db, records):
    with pytest.raises(IntegrityError) as error:
        with transaction(db) as session:
            other = Course(name="Autre", owner=User(email=f"{uuid4()}@example.test", password_hash="test"))
            doc = Document(course=other, filename="autre.pdf", storage_key=str(uuid4()))
            session.add(Citation(document=doc, message=session.get(Message, records[0]),
                                 chunk_id=uuid4(), page_number=1))
    assert error.value.orig.diag.constraint_name == "ck_citations_permitted_audience"


def test_invalid_document_state(db, records):
    with pytest.raises(IntegrityError) as error:
        with transaction(db) as session:
            session.get(Document, records[1]).status = "ready"
    assert error.value.orig.sqlstate == "23514"


def test_unavailable_database():
    # Port réservé par le test, sans serveur à l'écoute.
    with socket.socket() as port:
        port.bind(("127.0.0.1", 0))
        url = connection_url(Settings()).set(host="127.0.0.1", port=port.getsockname()[1])
        engine = create_engine(url, connect_args={"connect_timeout": 2})
        try:
            assert not database_available(engine)
        finally:
            engine.dispose()


def test_migrated_history(db):
    with transaction(db) as session:
        user = session.scalar(select(User).where(User.email == "legacy@example.test"))
        course, = user.courses
        doc, = course.documents
        chat, = course.conversations
        msg, = chat.messages
        cite, = msg.citations
        assert user.role == "STUDENT" and doc.visibility == "PERSONAL"
        assert doc.owner_id == chat.owner_id == msg.owner_id == cite.owner_id == user.user_id
        assert cite.document is doc and cite.page_number == 2


def test_shared_personal_and_revocation(db):
    with transaction(db) as session:
        admin = User(email=f"{uuid4()}@example.test", password_hash="test", role="ADMIN")
        alice, bob = [User(email=f"{uuid4()}@example.test", password_hash="test") for _ in range(2)]
        session.add_all([admin, alice, bob])
        session.flush()
        official, private = [
            Document(owner_id=u.user_id, visibility=scope, filename="guide.pdf", storage_key=str(uuid4()),
                     status="ready", chunk_count=1)
            for u, scope in [(admin, "UNIVERSITY"), (alice, "PERSONAL")]
        ]
        chat = Conversation(owner_id=bob.user_id, title="Guide officiel")
        answer = Message(conversation=chat, role="assistant", position=1, text="Source", outcome="answered")
        citation = Citation(message=answer, document=official, chunk_id=uuid4(), page_number=1)
        session.add_all([private, citation])
        session.flush()
        assert chat in session.scalars(student_conversations(bob)).all()
        assert chat not in session.scalars(student_conversations(alice)).all()
        with pytest.raises(PermissionError):
            student_conversations(admin)
        official.status, official.chunk_count = "indexing", 0
        assert official not in session.scalars(visible_documents(alice)).all()
        assert official in session.scalars(visible_documents(admin)).all()
        official.status, official.chunk_count = "ready", 1
        for student in [alice, bob]:
            assert official in session.scalars(searchable_documents(student, "UNIVERSITY")).all()
        assert private in session.scalars(searchable_documents(alice, "PERSONAL")).all()
        assert private not in session.scalars(visible_documents(bob)).all()
        assert private not in session.scalars(visible_documents(admin)).all()
        with pytest.raises(PermissionError):
            revoke_university_document(session, alice, official.document_id)
        assert not revoke_university_document(session, admin, private.document_id)
        assert revoke_university_document(session, admin, official.document_id)
        assert official not in session.scalars(searchable_documents(bob, "UNIVERSITY")).all()
        assert official not in session.scalars(visible_documents(alice)).all()
        assert citation.document_id == official.document_id


def test_student_cannot_publish_official(db):
    with pytest.raises(IntegrityError) as error:
        with transaction(db) as session:
            student = User(email=f"{uuid4()}@example.test", password_hash="test")
            session.add(student)
            session.flush()
            session.add(Document(owner_id=student.user_id, visibility="UNIVERSITY",
                                 filename="guide.pdf", storage_key=str(uuid4())))
    assert error.value.orig.sqlstate == "23503"


def test_local_admin_provisioning(db, monkeypatch):
    from services.api_gateway.app import provision_admin
    from pwdlib import PasswordHash

    email = "operator@example.test"
    password = uuid4().hex
    monkeypatch.setattr(provision_admin, "transaction", lambda: transaction(db))
    monkeypatch.setattr(provision_admin.sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr("builtins.input", lambda _: email)
    monkeypatch.setattr(provision_admin.getpass, "getpass", lambda _: password)
    assert provision_admin.main() == 0
    with transaction(db) as session:
        user = session.scalar(select(User).where(User.email == email))
        assert user.role == "ADMIN"
        assert PasswordHash.recommended().verify(password, user.password_hash)
    with pytest.raises(SystemExit, match="déjà utilisée"):
        provision_admin.main()
