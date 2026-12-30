"""apply from link: link_imports history, applications.origin, job_listings.extraction_method (PRD v1.2 Phase 1)

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-30
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

import app.core.db

revision: str = '0004'
down_revision: Union[str, Sequence[str], None] = '0003'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('link_imports',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('url', sa.String(length=2048), nullable=False),
    sa.Column('canonical_url', sa.String(length=2048), nullable=False),
    sa.Column('status', sa.String(length=20), nullable=False),
    sa.Column('job_listing_id', sa.Uuid(), nullable=True),
    sa.Column('application_id', sa.Uuid(), nullable=True),
    sa.Column('error_code', sa.String(length=60), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', app.core.db.UTCDateTime(timezone=True), nullable=False),
    sa.Column('updated_at', app.core.db.UTCDateTime(timezone=True), nullable=False),
    sa.CheckConstraint("status IN ('needs_text','imported','prepared','failed')", name=op.f('ck_link_imports_status')),
    sa.ForeignKeyConstraint(['application_id'], ['applications.id'], name=op.f('fk_link_imports_application_id_applications'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['job_listing_id'], ['job_listings.id'], name=op.f('fk_link_imports_job_listing_id_job_listings'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_link_imports_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_link_imports'))
    )
    with op.batch_alter_table('link_imports', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_link_imports_user_id'), ['user_id'], unique=False)
    with op.batch_alter_table('applications') as batch:
        batch.add_column(sa.Column('origin', sa.String(length=20), nullable=False, server_default='discovered'))
    with op.batch_alter_table('job_listings') as batch:
        batch.add_column(sa.Column('extraction_method', sa.String(length=20), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('job_listings') as batch:
        batch.drop_column('extraction_method')
    with op.batch_alter_table('applications') as batch:
        batch.drop_column('origin')
    with op.batch_alter_table('link_imports', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_link_imports_user_id'))
    op.drop_table('link_imports')
