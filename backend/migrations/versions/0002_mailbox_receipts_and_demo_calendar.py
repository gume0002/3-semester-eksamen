"""US2: kvitteringer for indgående mails og fiktiv demokalender.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-09
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('mailbox_receipts',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('member_site_id', sa.UUID(), nullable=False),
    sa.Column('mailbox', sa.String(length=254), nullable=False),
    sa.Column('uidvalidity', sa.BigInteger(), nullable=False),
    sa.Column('uid', sa.BigInteger(), nullable=False),
    sa.Column('internet_message_id', sa.String(length=300), nullable=True),
    sa.Column('content_hash', sa.String(length=64), nullable=False),
    sa.Column('result', sa.String(length=20), nullable=False),
    sa.Column('reason_code', sa.String(length=60), nullable=True),
    sa.Column('mail_message_id', sa.UUID(), nullable=True),
    sa.Column('received_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("result IN ('linked', 'own_notification', 'unmatched', 'conflict', 'unsupported')", name='result_valid'),
    sa.ForeignKeyConstraint(['mail_message_id'], ['mail_messages.id'], ),
    sa.ForeignKeyConstraint(['member_site_id'], ['member_sites.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('mailbox', 'uidvalidity', 'uid', name='uq_receipt_imap_identity')
    )
    op.create_index(op.f('ix_mailbox_receipts_internet_message_id'), 'mailbox_receipts', ['internet_message_id'], unique=False)
    op.create_index(op.f('ix_mailbox_receipts_member_site_id'), 'mailbox_receipts', ['member_site_id'], unique=False)
    op.create_table('demo_calendar_connections',
    sa.Column('member_site_id', sa.UUID(), nullable=False),
    sa.Column('connected', sa.Boolean(), nullable=False),
    sa.Column('snapshot_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('valid_until', sa.DateTime(timezone=True), nullable=True),
    sa.Column('snapshot', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('source_error', sa.String(length=60), nullable=True),
    sa.ForeignKeyConstraint(['member_site_id'], ['member_sites.id'], ),
    sa.PrimaryKeyConstraint('member_site_id')
    )


def downgrade() -> None:
    op.drop_table('demo_calendar_connections')
    op.drop_index(op.f('ix_mailbox_receipts_member_site_id'), table_name='mailbox_receipts')
    op.drop_index(op.f('ix_mailbox_receipts_internet_message_id'), table_name='mailbox_receipts')
    op.drop_table('mailbox_receipts')
