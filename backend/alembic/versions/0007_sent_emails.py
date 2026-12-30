"""apply by email: sent_emails, email confirmation binding, submission_mode 'email' (PRD v1.2 Phase 4)

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-30
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

import app.core.db

revision: str = '0007'
down_revision: Union[str, Sequence[str], None] = '0006'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('sent_emails',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('application_id', sa.Uuid(), nullable=True),
    sa.Column('mail_account_id', sa.Uuid(), nullable=True),
    sa.Column('provider', sa.String(length=20), nullable=False),
    sa.Column('from_address', sa.String(length=320), nullable=False),
    sa.Column('to_address', app.core.db.EncryptedText(), nullable=False),
    sa.Column('recipient_domain', sa.String(length=255), nullable=False),
    sa.Column('subject', app.core.db.EncryptedText(), nullable=False),
    sa.Column('body', app.core.db.EncryptedText(), nullable=False),
    sa.Column('attachment_name', sa.String(length=255), nullable=False),
    sa.Column('attachment_storage_ref', sa.String(length=512), nullable=True),
    sa.Column('attachment_hash', sa.String(length=64), nullable=False),
    sa.Column('attachment_size', sa.Integer(), nullable=False),
    sa.Column('message_id', sa.String(length=255), nullable=False),
    sa.Column('provider_message_id', sa.String(length=255), nullable=True),
    sa.Column('status', sa.String(length=20), nullable=False),
    sa.Column('error', sa.Text(), nullable=True),
    sa.Column('created_at', app.core.db.UTCDateTime(timezone=True), nullable=False),
    sa.Column('sent_at', app.core.db.UTCDateTime(timezone=True), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.CheckConstraint("status IN ('sending','sent','failed','unclear')", name=op.f('ck_sent_emails_status')),
    sa.ForeignKeyConstraint(['application_id'], ['applications.id'], name=op.f('fk_sent_emails_application_id_applications'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['mail_account_id'], ['mail_accounts.id'], name=op.f('fk_sent_emails_mail_account_id_mail_accounts'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_sent_emails_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_sent_emails'))
    )
    with op.batch_alter_table('sent_emails', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_sent_emails_user_id'), ['user_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_sent_emails_application_id'), ['application_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_sent_emails_created_at'), ['created_at'], unique=False)
    with op.batch_alter_table('applications') as batch:
        batch.add_column(sa.Column('email_subject', sa.String(length=255), nullable=True))
        batch.drop_constraint(op.f('ck_applications_mode'), type_='check')
        batch.create_check_constraint(op.f('ck_applications_mode'), "submission_mode IN ('manual_handoff','connector','email')")
    with op.batch_alter_table('application_confirmations') as batch:
        batch.add_column(sa.Column('email_binding_hash', sa.String(length=64), nullable=True))
        batch.add_column(sa.Column('mail_account_id', sa.Uuid(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('application_confirmations') as batch:
        batch.drop_column('mail_account_id')
        batch.drop_column('email_binding_hash')
    op.execute("UPDATE applications SET submission_mode = 'manual_handoff' WHERE submission_mode = 'email'")
    with op.batch_alter_table('applications') as batch:
        batch.drop_constraint(op.f('ck_applications_mode'), type_='check')
        batch.create_check_constraint(op.f('ck_applications_mode'), "submission_mode IN ('manual_handoff','connector')")
        batch.drop_column('email_subject')
    with op.batch_alter_table('sent_emails', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_sent_emails_created_at'))
        batch_op.drop_index(batch_op.f('ix_sent_emails_application_id'))
        batch_op.drop_index(batch_op.f('ix_sent_emails_user_id'))
    op.drop_table('sent_emails')
