"""Add AI state persistence tables

Revision ID: 001_ai_persistence
Revises: None
Create Date: 2026-07-31
"""

from alembic import op
import sqlalchemy as sa

revision = "001_ai_persistence"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # AI State table
    op.create_table(
        "ai_state",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), nullable=False, index=True),
        sa.Column("state_type", sa.String(50), nullable=False),
        sa.Column("data_json", sa.JSON, nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("checkpoint_id", sa.String(36), nullable=True, index=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_ai_state_user_type", "ai_state", ["user_id", "state_type"])
    op.create_index("ix_ai_state_user_type_active", "ai_state", ["user_id", "state_type", "is_active"])
    op.create_index("ix_ai_state_checkpoint", "ai_state", ["checkpoint_id"])
    op.create_index("ix_ai_state_created", "ai_state", ["created_at"])

    # AI Memory Metadata table
    op.create_table(
        "ai_memory_metadata",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), nullable=False, index=True),
        sa.Column("memory_id", sa.String(50), nullable=False, index=True),
        sa.Column("memory_type", sa.String(30), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("importance", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="1.0"),
        sa.Column("category", sa.String(50), nullable=False, server_default="general"),
        sa.Column("tags_json", sa.JSON, nullable=True),
        sa.Column("source", sa.String(30), nullable=False, server_default="user_message"),
        sa.Column("expiry_policy", sa.String(20), nullable=False, server_default="gradual"),
        sa.Column("access_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_accessed", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("decay_score", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("metadata_json", sa.JSON, nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_ai_mem_meta_user_importance", "ai_memory_metadata", ["user_id", "importance"])
    op.create_index("ix_ai_mem_meta_user_category", "ai_memory_metadata", ["user_id", "category"])
    op.create_index("ix_ai_mem_meta_user_accessed", "ai_memory_metadata", ["user_id", "last_accessed"])

    # AI Conversation Summaries table
    op.create_table(
        "ai_conversation_summaries",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), nullable=False, index=True),
        sa.Column("conversation_id", sa.String(36), nullable=False, index=True),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("key_topics_json", sa.JSON, nullable=True),
        sa.Column("emotional_arc", sa.String(100), nullable=False, server_default="neutral"),
        sa.Column("relationship_impact", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("importance_score", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("message_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("duration_seconds", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("metadata_json", sa.JSON, nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_ai_conv_sum_user_created", "ai_conversation_summaries", ["user_id", "created_at"])


def downgrade() -> None:
    op.drop_table("ai_conversation_summaries")
    op.drop_table("ai_memory_metadata")
    op.drop_table("ai_state")
