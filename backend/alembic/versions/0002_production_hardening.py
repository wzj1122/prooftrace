"""production hardening

Revision ID: 9c4f20a71d22
Revises: 53433a6d75e8
Create Date: 2026-11-30 02:00:00
"""
from alembic import op
import sqlalchemy as sa

import app.models.base
import app.models.types

revision = "9c4f20a71d22"
down_revision = "53433a6d75e8"
branch_labels = None
depends_on = None


def _id():
    return sa.Column("id", app.models.base.GUID(), nullable=False)


def _created():
    return sa.Column("created_at", app.models.types.UTCDateTime(), nullable=False)


def upgrade() -> None:
    op.create_table(
        "auth_sessions",
        _id(), sa.Column("user_id", app.models.base.GUID(), nullable=False),
        sa.Column("jti", sa.String(64), nullable=False), sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("issued_at", app.models.types.UTCDateTime(), nullable=False),
        sa.Column("expires_at", app.models.types.UTCDateTime(), nullable=False),
        sa.Column("revoked_at", app.models.types.UTCDateTime(), nullable=True),
        sa.Column("user_agent", sa.String(500), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"), sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("jti"),
    )
    op.create_index("ix_auth_sessions_user_id", "auth_sessions", ["user_id"])
    op.create_index("ix_auth_sessions_jti", "auth_sessions", ["jti"], unique=True)
    op.create_index("ix_auth_sessions_token_hash", "auth_sessions", ["token_hash"])
    op.create_index("ix_auth_sessions_expires_at", "auth_sessions", ["expires_at"])

    op.create_table(
        "ws_tickets", _id(), sa.Column("session_id", app.models.base.GUID(), nullable=False),
        sa.Column("user_id", app.models.base.GUID(), nullable=False), sa.Column("ticket_hash", sa.String(64), nullable=False),
        sa.Column("expires_at", app.models.types.UTCDateTime(), nullable=False),
        sa.Column("consumed_at", app.models.types.UTCDateTime(), nullable=True), _created(),
        sa.ForeignKeyConstraint(["session_id"], ["review_sessions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"), sa.UniqueConstraint("ticket_hash"),
    )
    op.create_index("ix_ws_tickets_session_id", "ws_tickets", ["session_id"])
    op.create_index("ix_ws_tickets_user_id", "ws_tickets", ["user_id"])
    op.create_index("ix_ws_tickets_ticket_hash", "ws_tickets", ["ticket_hash"], unique=True)
    op.create_index("ix_ws_tickets_expires_at", "ws_tickets", ["expires_at"])

    op.create_table(
        "uploads", _id(), sa.Column("paper_id", app.models.base.GUID(), nullable=False),
        sa.Column("project_id", app.models.base.GUID(), nullable=False), sa.Column("file_name", sa.String(255), nullable=False),
        sa.Column("content_type", sa.String(120), nullable=False), sa.Column("declared_size", sa.Integer(), nullable=False),
        sa.Column("actual_size", sa.Integer(), nullable=True), sa.Column("sha256", sa.String(64), nullable=True),
        sa.Column("storage_key", sa.String(500), nullable=True), sa.Column("status", sa.String(20), nullable=False),
        sa.Column("expires_at", app.models.types.UTCDateTime(), nullable=False), _created(),
        sa.Column("completed_at", app.models.types.UTCDateTime(), nullable=True),
        sa.ForeignKeyConstraint(["paper_id"], ["papers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"), sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_uploads_paper_id", "uploads", ["paper_id"])
    op.create_index("ix_uploads_project_id", "uploads", ["project_id"])

    op.create_table(
        "jobs", _id(), sa.Column("job_type", sa.String(40), nullable=False),
        sa.Column("project_id", app.models.base.GUID(), nullable=True), sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("result", sa.JSON(), nullable=True), sa.Column("status", sa.String(20), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False), sa.Column("max_retries", sa.Integer(), nullable=False),
        sa.Column("idempotency_key", sa.String(200), nullable=True),
        sa.Column("lease_until", app.models.types.UTCDateTime(), nullable=True),
        sa.Column("next_run_at", app.models.types.UTCDateTime(), nullable=False),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("created_by", app.models.base.GUID(), nullable=True), _created(),
        sa.Column("started_at", app.models.types.UTCDateTime(), nullable=True),
        sa.Column("finished_at", app.models.types.UTCDateTime(), nullable=True),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"), sa.UniqueConstraint("idempotency_key"),
    )
    op.create_index("ix_jobs_job_type", "jobs", ["job_type"])
    op.create_index("ix_jobs_project_id", "jobs", ["project_id"])
    op.create_index("ix_jobs_status", "jobs", ["status"])
    op.create_index("ix_jobs_next_run_at", "jobs", ["next_run_at"])
    op.create_index("ix_jobs_status_next_run", "jobs", ["status", "next_run_at"])
    op.create_index("ix_jobs_lease", "jobs", ["lease_until"])

    op.create_table(
        "outbox_events", _id(), sa.Column("job_id", app.models.base.GUID(), nullable=True),
        sa.Column("event_type", sa.String(80), nullable=False), sa.Column("aggregate_id", sa.String(100), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False), _created(),
        sa.Column("published_at", app.models.types.UTCDateTime(), nullable=True),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.id"], ondelete="CASCADE"), sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_outbox_events_job_id", "outbox_events", ["job_id"])
    op.create_index("ix_outbox_events_aggregate_id", "outbox_events", ["aggregate_id"])
    op.create_index("ix_outbox_events_created_at", "outbox_events", ["created_at"])

    op.create_table(
        "activities", _id(), sa.Column("project_id", app.models.base.GUID(), nullable=False),
        sa.Column("actor_id", app.models.base.GUID(), nullable=True), sa.Column("action", sa.String(100), nullable=False),
        sa.Column("target_type", sa.String(40), nullable=False), sa.Column("target_id", sa.String(100), nullable=False),
        sa.Column("metadata", sa.JSON(), nullable=False), _created(),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="SET NULL"), sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_activities_project_id", "activities", ["project_id"])
    op.create_index("ix_activities_target_id", "activities", ["target_id"])
    op.create_index("ix_activity_project_created", "activities", ["project_id", "created_at"])

    op.create_table(
        "issue_transitions", _id(), sa.Column("issue_id", app.models.base.GUID(), nullable=False),
        sa.Column("from_status", sa.String(30), nullable=True), sa.Column("to_status", sa.String(30), nullable=False),
        sa.Column("actor_id", app.models.base.GUID(), nullable=True), sa.Column("note", sa.Text(), nullable=True), _created(),
        sa.ForeignKeyConstraint(["issue_id"], ["review_issues.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="SET NULL"), sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_issue_transitions_issue_id", "issue_transitions", ["issue_id"])

    op.create_table(
        "idempotency_records", _id(), sa.Column("scope", sa.String(120), nullable=False),
        sa.Column("key", sa.String(200), nullable=False), sa.Column("user_id", app.models.base.GUID(), nullable=True),
        sa.Column("request_hash", sa.String(64), nullable=False), sa.Column("response_status", sa.Integer(), nullable=False),
        sa.Column("response_body", sa.JSON(), nullable=False), sa.Column("resource_id", sa.String(100), nullable=True),
        sa.Column("expires_at", app.models.types.UTCDateTime(), nullable=False), _created(),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"), sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("scope", "key", name="uq_idempotency_scope_key"),
    )
    op.create_index("ix_idempotency_expires", "idempotency_records", ["expires_at"])

    op.create_table(
        "document_pages", _id(), sa.Column("paper_id", app.models.base.GUID(), nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=False), sa.Column("parse_version", sa.Integer(), nullable=False),
        sa.Column("width", sa.Float(), nullable=False), sa.Column("height", sa.Float(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False), _created(),
        sa.ForeignKeyConstraint(["paper_id"], ["papers.id"], ondelete="CASCADE"), sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_document_pages_paper_id", "document_pages", ["paper_id"])
    op.create_index("ix_document_page_paper", "document_pages", ["paper_id", "page_number"])

    op.create_table(
        "demo_state", sa.Column("id", sa.Integer(), nullable=False), sa.Column("generation", sa.Integer(), nullable=False),
        sa.Column("last_reset_at", app.models.types.UTCDateTime(), nullable=True),
        sa.Column("reset_token_hash", sa.String(64), nullable=True), sa.PrimaryKeyConstraint("id"),
    )

    with op.batch_alter_table("text_blocks") as batch:
        batch.add_column(sa.Column("block_index", sa.Integer(), nullable=False, server_default="0"))
        batch.drop_constraint("uq_text_block_page", type_="unique")
        batch.create_unique_constraint("uq_text_block_page_index", ["paper_id", "page_number", "parse_version", "block_index"])
    with op.batch_alter_table("evidence") as batch:
        batch.add_column(sa.Column("verified_at", app.models.types.UTCDateTime(), nullable=True))
        batch.create_foreign_key("fk_evidence_issue", "review_issues", ["issue_id"], ["id"], ondelete="SET NULL")
    if op.get_bind().dialect.name == "sqlite":
        # SQLite does not retain the name of the anonymous UNIQUE(issue_id)
        # constraint from 0001, so rebuild the table and keep exactly one.
        op.create_table(
            "tasks_hardened",
            sa.Column("id", app.models.base.GUID(), nullable=False),
            sa.Column("issue_id", app.models.base.GUID(), nullable=False),
            sa.Column("project_id", app.models.base.GUID(), nullable=False),
            sa.Column("title", sa.String(200), nullable=False),
            sa.Column("assignee_id", app.models.base.GUID(), nullable=True),
            sa.Column("status", sa.String(20), nullable=False),
            sa.Column("priority", sa.String(20), nullable=False),
            sa.Column("due_at", app.models.types.UTCDateTime(), nullable=True),
            sa.Column("completed_at", app.models.types.UTCDateTime(), nullable=True),
            sa.Column("version", sa.Integer(), nullable=False),
            sa.Column("created_at", app.models.types.UTCDateTime(), nullable=False),
            sa.Column("updated_at", app.models.types.UTCDateTime(), nullable=False),
            sa.ForeignKeyConstraint(["assignee_id"], ["users.id"]),
            sa.ForeignKeyConstraint(["issue_id"], ["review_issues.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"), sa.UniqueConstraint("issue_id"),
        )
        op.execute("INSERT INTO tasks_hardened SELECT id, issue_id, project_id, title, assignee_id, status, priority, due_at, completed_at, version, created_at, updated_at FROM tasks")
        op.drop_table("tasks")
        op.rename_table("tasks_hardened", "tasks")
        op.create_index("ix_tasks_project_id", "tasks", ["project_id"])
        op.create_index("ix_tasks_issue_id", "tasks", ["issue_id"])
    else:
        with op.batch_alter_table("tasks") as batch:
            batch.drop_constraint("uq_task_issue", type_="unique")
            batch.create_index("ix_tasks_issue_id", ["issue_id"])
    with op.batch_alter_table("reports") as batch:
        batch.add_column(sa.Column("version", sa.Integer(), nullable=False, server_default="1"))
        batch.add_column(sa.Column("filter_snapshot", sa.JSON(), nullable=False, server_default="{}"))
        batch.add_column(sa.Column("snapshot", sa.JSON(), nullable=True))
        batch.add_column(sa.Column("snapshot_hash", sa.String(64), nullable=True))
        batch.add_column(sa.Column("supersedes_id", app.models.base.GUID(), nullable=True))
        batch.create_foreign_key("fk_reports_supersedes", "reports", ["supersedes_id"], ["id"], ondelete="SET NULL")
        batch.create_index("ix_reports_snapshot_hash", ["snapshot_hash"])


def downgrade() -> None:
    with op.batch_alter_table("reports") as batch:
        batch.drop_index("ix_reports_snapshot_hash")
        batch.drop_constraint("fk_reports_supersedes", type_="foreignkey")
        batch.drop_column("supersedes_id")
        batch.drop_column("snapshot_hash")
        batch.drop_column("snapshot")
        batch.drop_column("filter_snapshot")
        batch.drop_column("version")
    with op.batch_alter_table("tasks") as batch:
        batch.drop_index("ix_tasks_issue_id")
        batch.create_unique_constraint("uq_task_issue", ["issue_id"])
    with op.batch_alter_table("evidence") as batch:
        batch.drop_constraint("fk_evidence_issue", type_="foreignkey")
        batch.drop_column("verified_at")
    with op.batch_alter_table("text_blocks") as batch:
        batch.drop_constraint("uq_text_block_page_index", type_="unique")
        batch.drop_column("block_index")
        batch.create_unique_constraint("uq_text_block_page", ["paper_id", "page_number", "parse_version"])
    for table in (
        "demo_state", "document_pages", "idempotency_records", "issue_transitions", "activities",
        "outbox_events", "jobs", "uploads", "ws_tickets", "auth_sessions",
    ):
        op.drop_table(table)
