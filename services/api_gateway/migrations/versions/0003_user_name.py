"""Nom du profil étudiant, facultatif pour les comptes existants."""
from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("users", sa.Column("name", sa.String(), nullable=True))


def downgrade():
    op.drop_column("users", "name")
