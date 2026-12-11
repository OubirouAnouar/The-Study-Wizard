"""Rôles et corpus partagés. Les identifiants et les liens historiques sont conservés."""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    # Alembic exécute toute la révision dans une transaction PostgreSQL.
    op.execute("""
        ALTER TABLE users ADD COLUMN role varchar NOT NULL DEFAULT 'STUDENT',
          ADD CONSTRAINT ck_users_account_role CHECK (role IN ('ADMIN','STUDENT')),
          ADD CONSTRAINT uq_users_user_id_role UNIQUE (user_id, role)
    """)
    op.execute("ALTER TABLE courses ADD CONSTRAINT uq_courses_course_id_user_id UNIQUE (course_id,user_id)")
    op.execute("""
        ALTER TABLE documents ADD COLUMN owner_id uuid,
          ADD COLUMN visibility varchar NOT NULL DEFAULT 'PERSONAL',
          ADD COLUMN deleted_at timestamptz,
          ALTER COLUMN course_id DROP NOT NULL
    """)
    op.execute("UPDATE documents d SET owner_id=c.user_id FROM courses c WHERE c.course_id=d.course_id")
    op.execute("""
        ALTER TABLE documents ALTER COLUMN owner_id SET NOT NULL,
          ADD COLUMN uploader_role varchar GENERATED ALWAYS AS
            (CASE WHEN visibility='UNIVERSITY' THEN 'ADMIN' ELSE 'STUDENT' END) STORED NOT NULL,
          ADD COLUMN audience varchar GENERATED ALWAYS AS
            (CASE WHEN visibility='UNIVERSITY' THEN 'UNIVERSITY' ELSE owner_id::text END) STORED NOT NULL,
          ADD CONSTRAINT ck_documents_visibility CHECK
            (visibility IN ('UNIVERSITY','PERSONAL') AND (visibility='PERSONAL' OR course_id IS NULL)),
          ADD CONSTRAINT uq_documents_document_id_audience UNIQUE (document_id,audience),
          ADD CONSTRAINT fk_documents_owner_id_uploader_role_users FOREIGN KEY (owner_id,uploader_role)
            REFERENCES users(user_id,role),
          ADD CONSTRAINT fk_documents_course_id_owner_id_courses FOREIGN KEY (course_id,owner_id)
            REFERENCES courses(course_id,user_id),
          DROP CONSTRAINT fk_documents_course_id_courses
    """)
    op.create_index("ix_documents_owner_id", "documents", ["owner_id"])
    op.execute("ALTER TABLE conversations ADD COLUMN owner_id uuid, ALTER COLUMN course_id DROP NOT NULL")
    op.execute("UPDATE conversations v SET owner_id=c.user_id FROM courses c WHERE c.course_id=v.course_id")
    op.execute("""
        ALTER TABLE conversations ALTER COLUMN owner_id SET NOT NULL,
          ADD CONSTRAINT fk_conversations_owner_id_users FOREIGN KEY (owner_id) REFERENCES users(user_id),
          ADD CONSTRAINT fk_conversations_course_id_owner_id_courses FOREIGN KEY (course_id,owner_id)
            REFERENCES courses(course_id,user_id),
          ADD CONSTRAINT uq_conversations_conversation_id_owner_id UNIQUE (conversation_id,owner_id),
          DROP CONSTRAINT fk_conversations_course_id_courses
    """)
    op.create_index("ix_conversations_owner_id", "conversations", ["owner_id"])
    op.execute("ALTER TABLE messages ADD COLUMN owner_id uuid, ALTER COLUMN course_id DROP NOT NULL")
    op.execute("UPDATE messages m SET owner_id=v.owner_id FROM conversations v WHERE m.conversation_id=v.conversation_id")
    op.execute("""
        ALTER TABLE messages ALTER COLUMN owner_id SET NOT NULL,
          ADD CONSTRAINT fk_messages_conversation_id_owner_id_conversations FOREIGN KEY (conversation_id,owner_id)
            REFERENCES conversations(conversation_id,owner_id),
          ADD CONSTRAINT uq_messages_message_id_owner_id_outcome UNIQUE (message_id,owner_id,outcome),
          DROP CONSTRAINT fk_messages_conversation_id_course_id_conversations
    """)
    op.execute("ALTER TABLE citations ADD COLUMN owner_id uuid, ADD COLUMN audience varchar, ALTER COLUMN course_id DROP NOT NULL")
    op.execute("""
        UPDATE citations c SET owner_id=m.owner_id, audience=d.audience FROM messages m, documents d
        WHERE c.message_id=m.message_id AND c.document_id=d.document_id
    """)
    op.execute("""
        ALTER TABLE citations ALTER COLUMN owner_id SET NOT NULL, ALTER COLUMN audience SET NOT NULL,
          ADD CONSTRAINT fk_citations_message_id_owner_id_outcome_messages FOREIGN KEY (message_id,owner_id,outcome)
            REFERENCES messages(message_id,owner_id,outcome),
          ADD CONSTRAINT fk_citations_document_id_audience_documents FOREIGN KEY (document_id,audience)
            REFERENCES documents(document_id,audience),
          ADD CONSTRAINT ck_citations_permitted_audience CHECK (audience='UNIVERSITY' OR audience=owner_id::text),
          DROP CONSTRAINT fk_citations_message_id_course_id_outcome_messages,
          DROP CONSTRAINT fk_citations_document_id_course_id_documents
    """)
    op.drop_constraint("uq_messages_message_id_course_id_outcome", "messages", type_="unique")


def downgrade():
    raise RuntimeError("Le modèle 0001 ne représente pas les guides partagés. Restaurer une sauvegarde si nécessaire.")
