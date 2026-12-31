"""CV designer: cv_style_settings, application_confirmations.cv_style_snapshot (PRD v1.2 Phases 5-6)

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-31
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import Text
from sqlalchemy.dialects import postgresql

import app.core.db

revision: str = '0008'
down_revision: Union[str, Sequence[str], None] = '0007'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSON = sa.JSON().with_variant(postgresql.JSONB(astext_type=Text()), 'postgresql')


def upgrade() -> None:
    op.create_table('cv_style_settings',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('style', JSON, nullable=False),
    sa.Column('updated_at', app.core.db.UTCDateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_cv_style_settings_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('user_id', name=op.f('pk_cv_style_settings'))
    )
    with op.batch_alter_table('application_confirmations') as batch:
        batch.add_column(sa.Column('cv_style_snapshot', JSON, nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('application_confirmations') as batch:
        batch.drop_column('cv_style_snapshot')
    op.drop_table('cv_style_settings')
