"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-12-01
"""
import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

TS = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", sa.String(16), nullable=False, server_default="student"),
        sa.Column("native_language", sa.String(8), nullable=False, server_default="ru"),
        sa.Column("ui_language", sa.String(8), nullable=False, server_default="ru"),
        sa.Column("consent_voice", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("consent_research", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("created_at", TS, nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "phrase_sets",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("type", sa.String(16), nullable=False),
        sa.Column("level", sa.String(8), nullable=False, server_default="A1"),
        sa.Column("description", sa.Text),
    )
    op.create_table(
        "phrases",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("set_id", sa.Integer, sa.ForeignKey("phrase_sets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("text_ky", sa.String(300), nullable=False),
        sa.Column("translation_ru", sa.String(300)),
        sa.Column("target_sounds", sa.JSON, nullable=False),
        sa.Column("target_grammar", sa.JSON, nullable=False),
        sa.Column("reference_audio_key", sa.String(300)),
        sa.Column("prompt", sa.Text),
    )
    op.create_index("ix_phrases_set_id", "phrases", ["set_id"])

    op.create_table(
        "attempts",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("phrase_id", sa.Integer, sa.ForeignKey("phrases.id", ondelete="SET NULL")),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("audio_key", sa.String(300)),
        sa.Column("input_text", sa.Text),
        sa.Column("overall_score", sa.Float),
        sa.Column("result_json", sa.JSON, nullable=False),
        sa.Column("model_version", sa.String(200), nullable=False),
        sa.Column("latency_ms", sa.Integer, nullable=False, server_default="0"),
        sa.Column("created_at", TS, nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_attempts_user_id", "attempts", ["user_id"])
    op.create_index("ix_attempts_phrase_id", "attempts", ["phrase_id"])
    op.create_index("ix_attempts_created_at", "attempts", ["created_at"])

    op.create_table(
        "attempt_errors",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("attempt_id", sa.Integer, sa.ForeignKey("attempts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("category", sa.String(16), nullable=False),
        sa.Column("code", sa.String(64), nullable=False),
        sa.Column("position", sa.Integer),
        sa.Column("expected", sa.String(100)),
        sa.Column("actual", sa.String(100)),
    )
    op.create_index("ix_attempt_errors_attempt_id", "attempt_errors", ["attempt_id"])
    op.create_index("ix_attempt_errors_code", "attempt_errors", ["code"])

    op.create_table(
        "api_keys",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("owner", sa.String(200), nullable=False),
        sa.Column("key_prefix", sa.String(16), nullable=False),
        sa.Column("key_hash", sa.String(128), nullable=False, unique=True),
        sa.Column("rate_limit", sa.Integer, nullable=False, server_default="60"),
        sa.Column("active", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("created_at", TS, nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_api_keys_key_prefix", "api_keys", ["key_prefix"])

    op.create_table(
        "model_versions",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("module", sa.String(32), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("metrics_json", sa.JSON, nullable=False),
        sa.Column("deployed_at", TS, nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("module", "name"),
    )

    # error_profile: aggregate of frequent errors per user (section 10)
    op.execute("""
        CREATE VIEW error_profile AS
        SELECT a.user_id, e.category, e.code, COUNT(*) AS count, MAX(a.created_at) AS last_seen
        FROM attempt_errors e JOIN attempts a ON a.id = e.attempt_id
        GROUP BY a.user_id, e.category, e.code
    """)


def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS error_profile")
    for t in ("model_versions", "api_keys", "attempt_errors", "attempts", "phrases", "phrase_sets", "users"):
        op.drop_table(t)
