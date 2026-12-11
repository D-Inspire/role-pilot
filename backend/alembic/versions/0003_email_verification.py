"""users: email verification (6-digit code, stored hashed)

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-11

Existing accounts are marked verified so nobody already signed up is locked out.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0003'
down_revision: Union[str, Sequence[str], None] = '0002'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('users') as batch:
        batch.add_column(sa.Column('email_verified_at', sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column('email_code_hash', sa.String(length=128), nullable=True))
        batch.add_column(sa.Column('email_code_expires_at', sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column('email_code_sent_at', sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column('email_code_attempts', sa.Integer(), nullable=False, server_default='0'))
    op.execute("UPDATE users SET email_verified_at = created_at WHERE email_verified_at IS NULL")


def downgrade() -> None:
    with op.batch_alter_table('users') as batch:
        batch.drop_column('email_code_attempts')
        batch.drop_column('email_code_sent_at')
        batch.drop_column('email_code_expires_at')
        batch.drop_column('email_code_hash')
        batch.drop_column('email_verified_at')
