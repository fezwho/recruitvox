"""interview plans

Revision ID: 0006
Revises: 0005
Create Date: 2027-01-02 02:30:00

"""

import json
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0006"
down_revision: str | Sequence[str] | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSONB = postgresql.JSONB(astext_type=sa.Text())


def _parts(minutes: int) -> str:
    """One topic between an opening and an end. Written out, because plan.py may change later."""
    opening = min(5, max(1, minutes // 4))
    closing = 1 if minutes < 20 else 2
    return json.dumps(
        [
            {"id": "opening", "kind": "opening", "title": "Opening", "minutes": opening},
            {
                "id": "topic-1",
                "kind": "topic",
                "title": "Skills for the job",
                "minutes": minutes - opening - closing,
            },
            {
                "id": "closing",
                "kind": "closing",
                "title": "Candidate's questions",
                "minutes": closing,
            },
        ]
    )


def upgrade() -> None:
    """Upgrade schema."""
    for name in ("practical", "practical_own"):
        op.add_column("jobs", sa.Column(name, JSONB, server_default="[]", nullable=False))
    for name in ("team_values", "tell_candidates"):
        op.add_column("jobs", sa.Column(name, sa.Text(), server_default="", nullable=False))
    op.add_column("jobs", sa.Column("parts", JSONB, nullable=True))

    db = op.get_bind()
    # Four minutes was the shortest. That leaves no room for a plan with three parts.
    db.execute(sa.text("UPDATE jobs SET interview_minutes = 5 WHERE interview_minutes < 5"))
    for job_id, minutes in db.execute(sa.text("SELECT id, interview_minutes FROM jobs")).all():
        # Nobody has seen this plan yet, so a person has to approve it.
        db.execute(
            sa.text(
                "UPDATE jobs SET parts = CAST(:parts AS jsonb), questions_approved_at = NULL "
                "WHERE id = :id"
            ),
            {"parts": _parts(minutes), "id": job_id},
        )
    for table in ("jobs", "candidates"):
        db.execute(
            sa.text(
                f"UPDATE {table} SET questions = (SELECT jsonb_agg(q || "
                """'{"part": "topic-1"}' ORDER BY n) """
                "FROM jsonb_array_elements(questions) WITH ORDINALITY AS list(q, n)) "
                "WHERE jsonb_array_length(questions) > 0"
            )
        )
    op.alter_column("jobs", "parts", nullable=False)
    # The interviewer needs a plan, which open links were made without. They need a new link.
    db.execute(
        sa.text(
            "UPDATE interviews SET expires_at = now() "
            "WHERE finished_at IS NULL AND expires_at > now()"
        )
    )


def downgrade() -> None:
    """Downgrade schema."""
    for table in ("jobs", "candidates"):
        op.execute(
            f"UPDATE {table} SET questions = (SELECT jsonb_agg(q - 'part' ORDER BY n) "
            "FROM jsonb_array_elements(questions) WITH ORDINALITY AS list(q, n)) "
            "WHERE jsonb_array_length(questions) > 0"
        )
    for name in ("parts", "tell_candidates", "team_values", "practical_own", "practical"):
        op.drop_column("jobs", name)
