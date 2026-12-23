"""stage 6: user accounts and per-user data scoping

Adds the `users` table (email/password + Google OAuth accounts) and a nullable `user_id`
foreign key on every per-user resource table, plus switches `ai_settings` from a single
global row to one row per account.

Written by hand (not left as Alembic's raw autogenerate output) for two reasons:

1. SQLite -- this project's default database -- can't apply most of these changes with plain
   ALTER TABLE (adding a foreign key, dropping/renaming a column, changing a primary key all
   require recreating the table). Every step below goes through `op.batch_alter_table(...)`,
   which does that table-recreate-and-copy safely and also works unchanged on Postgres, so this
   migration runs the same way on either database.

2. `ai_settings` had exactly one global row (id=1) pre-Stage-6. There is no reliable way for a
   migration to know which *user* that row's saved API key belongs to -- that's a judgment call
   for a human, not a migration script. So this migration drops the old `ai_settings` table and
   recreates it empty with `user_id` as its primary key. **Whoever had AI settings configured
   before this migration will need to re-enter their API key/provider once they're signed in.**
   This only affects the AI-provider settings (OpenAI/Anthropic/Ollama key + model); nothing
   else is lost.

IMPORTANT -- before running `alembic upgrade head` against Jahid's real, already-populated
database for the first time: that database already has every table this migration's parent
revision (8328e531982a) would otherwise create. Stamp it as already being at that revision
first, so only this migration's *actual* changes get applied:

    alembic stamp 8328e531982a
    alembic upgrade head

Then run `python -m app.cli create-owner-account --email <you>` once, to create the first
account and attach every pre-existing report/build/watchlist row (now sitting with
user_id = NULL) to it.

Revision ID: 5d6bae075ea5
Revises: 8328e531982a
Create Date: 2026-12-23 23:02:00.939930

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '5d6bae075ea5'
down_revision: Union[str, Sequence[str], None] = '8328e531982a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Every table that gains a nullable user_id FK in this migration (mirrors
# app.auth.service._USER_SCOPED_MODELS).
_USER_SCOPED_TABLES = [
    "keyword_reports", "competitor_reports", "category_reports", "niche_reports",
    "plan_reports", "pricing_calculations", "title_builds", "listing_builds",
    "compliance_checks", "tracked_books", "launch_plans", "ads_exports",
]


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=True),
        sa.Column("google_sub", sa.String(length=255), nullable=True),
        sa.Column("role", sa.String(length=16), nullable=False),
        sa.Column("plan", sa.String(length=16), nullable=False),
        sa.Column("stripe_customer_id", sa.String(length=255), nullable=True),
        sa.Column("stripe_subscription_id", sa.String(length=255), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_users_email"), "users", ["email"], unique=True)
    op.create_index(op.f("ix_users_google_sub"), "users", ["google_sub"], unique=True)

    for table in _USER_SCOPED_TABLES:
        with op.batch_alter_table(table) as batch_op:
            batch_op.add_column(sa.Column("user_id", sa.Integer(), nullable=True))
            batch_op.create_index(f"ix_{table}_user_id", ["user_id"], unique=False)
            batch_op.create_foreign_key(f"fk_{table}_user_id_users", "users", ["user_id"], ["id"])

    # tracked_books: uniqueness becomes per-account (two users can each track the same
    # real-world book independently), so swap the old global (asin, marketplace) constraint.
    with op.batch_alter_table("tracked_books") as batch_op:
        batch_op.drop_constraint("uq_tracked_book_asin_mp", type_="unique")
        batch_op.create_unique_constraint(
            "uq_tracked_book_user_asin_mp", ["user_id", "asin", "marketplace"]
        )

    # ai_settings: singleton (id=1) -> one row per account (user_id as the primary key).
    # See the module docstring for why the old row isn't carried over automatically.
    op.drop_table("ai_settings")
    op.create_table(
        "ai_settings",
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("provider", sa.String(length=16), nullable=True),
        sa.Column("api_key", sa.Text(), nullable=True),
        sa.Column("model", sa.String(length=128), nullable=True),
        sa.Column("ollama_base_url", sa.String(length=255), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_ai_settings_user_id_users"),
        sa.PrimaryKeyConstraint("user_id"),
    )


def downgrade() -> None:
    op.drop_table("ai_settings")
    op.create_table(
        "ai_settings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("provider", sa.String(length=16), nullable=True),
        sa.Column("api_key", sa.Text(), nullable=True),
        sa.Column("model", sa.String(length=128), nullable=True),
        sa.Column("ollama_base_url", sa.String(length=255), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )

    with op.batch_alter_table("tracked_books") as batch_op:
        batch_op.drop_constraint("uq_tracked_book_user_asin_mp", type_="unique")
        batch_op.create_unique_constraint("uq_tracked_book_asin_mp", ["asin", "marketplace"])

    for table in _USER_SCOPED_TABLES:
        with op.batch_alter_table(table) as batch_op:
            batch_op.drop_constraint(f"fk_{table}_user_id_users", type_="foreignkey")
            batch_op.drop_index(f"ix_{table}_user_id")
            batch_op.drop_column("user_id")

    op.drop_index(op.f("ix_users_google_sub"), table_name="users")
    op.drop_index(op.f("ix_users_email"), table_name="users")
    op.drop_table("users")
