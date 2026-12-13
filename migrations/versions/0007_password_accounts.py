"""Add username credentials and verification tokens to existing accounts."""

import sqlalchemy as sa
from alembic import op


revision = "0007_password_accounts"
down_revision = "0006_shared_login_limits"
branch_labels = None
depends_on = None

USER_CHECKS = {
    "ck_users_has_sign_in_method": "google_subject IS NOT NULL OR username IS NOT NULL",
    "ck_users_password_credentials_pair": "(username IS NULL) = (password_hash IS NULL)",
    "ck_users_username_format": "username ~ '^[a-z0-9_]{3,32}$'",
    "ck_users_verified_email_present": "email_verified_at IS NULL OR email IS NOT NULL",
    "ck_users_password_recovery_verified": "password_hash IS NULL OR email_verified_at IS NOT NULL",
}


def upgrade() -> None:
    op.alter_column("users", "google_subject", existing_type=sa.String(255), nullable=True)
    op.alter_column("users", "email", existing_type=sa.String(254), nullable=True)
    op.add_column("users", sa.Column("username", sa.String(32)))
    op.add_column("users", sa.Column("password_hash", sa.Text()))
    op.add_column("users", sa.Column("email_verified_at", sa.DateTime(timezone=True)))
    op.create_unique_constraint("uq_users_username", "users", ["username"])
    for name, expression in USER_CHECKS.items():
        op.create_check_constraint(name, "users", expression)

    op.create_table(
        "email_auth_tokens",
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE")),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("purpose", sa.String(20), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("purpose IN ('verify_email', 'reset_password')", name="ck_email_auth_tokens_purpose"),
        sa.CheckConstraint("purpose <> 'reset_password' OR user_id IS NOT NULL", name="ck_email_auth_tokens_reset_owner"),
    )
    for column in ("email", "expires_at"):
        op.create_index(f"ix_email_auth_tokens_{column}", "email_auth_tokens", [column])


def downgrade() -> None:
    connection = op.get_bind()
    # Dropping password credentials would lock users out and erase account data.
    if connection.scalar(sa.text("SELECT EXISTS (SELECT 1 FROM users WHERE username IS NOT NULL)")):
        raise RuntimeError("Cannot downgrade while password accounts exist")
    op.drop_table("email_auth_tokens")
    for name in USER_CHECKS:
        op.drop_constraint(name, "users", type_="check")
    op.drop_constraint("uq_users_username", "users", type_="unique")
    for column in ("email_verified_at", "password_hash", "username"):
        op.drop_column("users", column)
    op.alter_column("users", "email", existing_type=sa.String(254), nullable=False)
    op.alter_column("users", "google_subject", existing_type=sa.String(255), nullable=False)
