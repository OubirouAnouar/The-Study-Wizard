"""Conserver l'ordre des marqueurs et l'extrait consultable dans l'historique."""
from alembic import op
import sqlalchemy as sa

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade():
    # Le rang et l'extrait des citations antérieures sont inconnus.
    op.add_column("citations", sa.Column("position", sa.Integer(), nullable=True))
    op.add_column("citations", sa.Column("passage", sa.String(), nullable=True))
    op.create_unique_constraint("uq_citations_message_id_position", "citations", ["message_id", "position"])
    op.create_check_constraint("positive_citation_position", "citations", "position >= 1")


def downgrade():
    op.drop_constraint("positive_citation_position", "citations", type_="check")
    op.drop_constraint("uq_citations_message_id_position", "citations", type_="unique")
    op.drop_column("citations", "passage")
    op.drop_column("citations", "position")
