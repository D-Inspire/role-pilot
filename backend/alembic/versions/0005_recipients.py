"""apply by email: job_listings.contact_email*, applications.recipient_* (PRD v1.2 Phase 2)

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-30
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0005'
down_revision: Union[str, Sequence[str], None] = '0004'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('job_listings') as batch:
        batch.add_column(sa.Column('contact_email', sa.String(length=320), nullable=True))
        batch.add_column(sa.Column('contact_email_source', sa.String(length=20), nullable=True))
    with op.batch_alter_table('applications') as batch:
        batch.add_column(sa.Column('recipient_email', sa.String(length=320), nullable=True))
        batch.add_column(sa.Column('recipient_source', sa.String(length=20), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('applications') as batch:
        batch.drop_column('recipient_source')
        batch.drop_column('recipient_email')
    with op.batch_alter_table('job_listings') as batch:
        batch.drop_column('contact_email_source')
        batch.drop_column('contact_email')
