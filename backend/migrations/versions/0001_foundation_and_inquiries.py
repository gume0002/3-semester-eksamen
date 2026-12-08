"""Fundament (steder, konti, sessioner) og US1 (indsendelse, forespørgsel, tickets, formularmails).

Revision ID: 0001
Revises: 
Create Date: 2026-12-08 18:06:52.783622
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Læsbar ticketreference (DH-000001) dannes fra denne sekvens.
    op.execute('CREATE SEQUENCE ticket_reference_seq')
    op.create_table('form_submissions',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('idempotency_key', sa.UUID(), nullable=False),
    sa.Column('payload_hash', sa.String(length=64), nullable=False),
    sa.Column('accepted_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('payload', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('customer_email', sa.String(length=254), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('idempotency_key')
    )
    op.create_table('member_sites',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('name', sa.String(length=200), nullable=False),
    sa.Column('active', sa.Boolean(), nullable=False),
    sa.Column('mailbox_address', sa.String(length=254), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('mailbox_address'),
    sa.UniqueConstraint('name')
    )
    op.create_table('accounts',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('login_normalized', sa.String(length=254), nullable=False),
    sa.Column('password_hash', sa.String(length=255), nullable=False),
    sa.Column('role', sa.String(length=20), nullable=False),
    sa.Column('member_site_id', sa.UUID(), nullable=True),
    sa.Column('active', sa.Boolean(), nullable=False),
    sa.CheckConstraint("(role = 'member' AND member_site_id IS NOT NULL) OR (role = 'head_office' AND member_site_id IS NULL)", name='role_matches_site'),
    sa.CheckConstraint("role IN ('member', 'head_office')", name='role_valid'),
    sa.ForeignKeyConstraint(['member_site_id'], ['member_sites.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('login_normalized'),
    sa.UniqueConstraint('member_site_id')
    )
    op.create_table('inquiries',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('submission_id', sa.UUID(), nullable=False),
    sa.Column('received_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('group_type', sa.String(length=30), nullable=False),
    sa.Column('group_name', sa.String(length=200), nullable=False),
    sa.Column('address', sa.String(length=300), nullable=False),
    sa.Column('postal_code', sa.String(length=20), nullable=False),
    sa.Column('city', sa.String(length=100), nullable=False),
    sa.Column('country', sa.String(length=100), nullable=False),
    sa.Column('phone', sa.String(length=50), nullable=False),
    sa.Column('leader_name', sa.String(length=200), nullable=False),
    sa.Column('leader_mobile', sa.String(length=50), nullable=False),
    sa.Column('leader_email', sa.String(length=254), nullable=False),
    sa.Column('people', sa.Integer(), nullable=False),
    sa.Column('men', sa.Integer(), nullable=False),
    sa.Column('women', sa.Integer(), nullable=False),
    sa.Column('group_leaders', sa.Integer(), nullable=False),
    sa.Column('arrival', sa.Date(), nullable=False),
    sa.Column('departure', sa.Date(), nullable=False),
    sa.Column('catering', sa.String(length=1000), nullable=False),
    sa.Column('alternative_arrival', sa.Date(), nullable=True),
    sa.Column('alternative_departure', sa.Date(), nullable=True),
    sa.Column('ean', sa.String(length=30), nullable=True),
    sa.Column('comments', sa.Text(), nullable=True),
    sa.Column('first_confirmed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('outcome_known', sa.Boolean(), nullable=False),
    sa.CheckConstraint("group_type IN ('lejrskole', 'sport', 'gruppe', 'moede_og_kursus')", name='group_type_valid'),
    sa.CheckConstraint('(alternative_arrival IS NULL AND alternative_departure IS NULL) OR (alternative_arrival IS NOT NULL AND alternative_departure IS NOT NULL AND alternative_departure > alternative_arrival)', name='alternative_pair_valid'),
    sa.CheckConstraint('departure > arrival', name='stay_has_night'),
    sa.CheckConstraint('group_leaders <= people', name='leaders_within_people'),
    sa.CheckConstraint('men + women <= people', name='genders_within_people'),
    sa.CheckConstraint('men >= 0 AND women >= 0 AND group_leaders >= 0', name='counts_non_negative'),
    sa.CheckConstraint('people >= 1', name='people_min'),
    sa.ForeignKeyConstraint(['submission_id'], ['form_submissions.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('submission_id')
    )
    op.create_index('ix_inquiries_received_group', 'inquiries', ['received_at', 'group_type'], unique=False)
    op.create_table('sessions',
    sa.Column('id_hash', sa.String(length=64), nullable=False),
    sa.Column('account_id', sa.UUID(), nullable=False),
    sa.Column('csrf_token_hash', sa.String(length=64), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['account_id'], ['accounts.id'], ),
    sa.PrimaryKeyConstraint('id_hash')
    )
    op.create_index(op.f('ix_sessions_account_id'), 'sessions', ['account_id'], unique=False)
    op.create_table('tickets',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('reference', sa.String(length=20), server_default=sa.text("'DH-' || lpad(nextval('ticket_reference_seq')::text, 6, '0')"), nullable=False),
    sa.Column('inquiry_id', sa.UUID(), nullable=False),
    sa.Column('member_site_id', sa.UUID(), nullable=False),
    sa.Column('state', sa.String(length=30), nullable=False),
    sa.Column('close_reason', sa.String(length=40), nullable=True),
    sa.Column('closed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.CheckConstraint("state IN ('open', 'booked', 'closed_without_booking', 'cancelled')", name='state_valid'),
    sa.ForeignKeyConstraint(['inquiry_id'], ['inquiries.id'], ),
    sa.ForeignKeyConstraint(['member_site_id'], ['member_sites.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('inquiry_id', 'member_site_id', name='uq_ticket_inquiry_site'),
    sa.UniqueConstraint('reference')
    )
    op.create_index(op.f('ix_tickets_inquiry_id'), 'tickets', ['inquiry_id'], unique=False)
    op.create_index('ix_tickets_site_state_created', 'tickets', ['member_site_id', 'state', 'created_at', 'id'], unique=False)
    op.create_table('mail_messages',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('ticket_id', sa.UUID(), nullable=False),
    sa.Column('submission_id', sa.UUID(), nullable=True),
    sa.Column('kind', sa.String(length=30), nullable=False),
    sa.Column('direction', sa.String(length=10), nullable=False),
    sa.Column('internet_message_id', sa.String(length=300), nullable=True),
    sa.Column('from_address', sa.String(length=254), nullable=False),
    sa.Column('to_address', sa.String(length=254), nullable=False),
    sa.Column('reply_to', sa.String(length=254), nullable=True),
    sa.Column('subject', sa.Text(), nullable=False),
    sa.Column('text_body', sa.Text(), nullable=False),
    sa.Column('raw_mime', sa.LargeBinary(), nullable=True),
    sa.Column('content_hash', sa.String(length=64), nullable=False),
    sa.Column('status', sa.String(length=20), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('accepted_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('error_code', sa.String(length=60), nullable=True),
    sa.CheckConstraint("direction IN ('outbound', 'inbound')", name='direction_valid'),
    sa.CheckConstraint("kind IN ('form_notification', 'offer', 'rejection', 'dialogue', 'booking_confirmation', 'customer_reply')", name='kind_valid'),
    sa.CheckConstraint("status IN ('draft', 'pending', 'sending', 'sent', 'failed', 'unknown', 'received')", name='status_valid'),
    sa.ForeignKeyConstraint(['submission_id'], ['form_submissions.id'], ),
    sa.ForeignKeyConstraint(['ticket_id'], ['tickets.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_mail_messages_internet_message_id'), 'mail_messages', ['internet_message_id'], unique=False)
    op.create_index('ix_mail_ticket_created', 'mail_messages', ['ticket_id', 'created_at', 'id'], unique=False)
    op.create_index('uq_mail_outbound_message_id', 'mail_messages', ['internet_message_id'], unique=True, postgresql_where=sa.text("direction = 'outbound'"))
    op.create_table('send_attempts',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('mail_message_id', sa.UUID(), nullable=False),
    sa.Column('content_hash', sa.String(length=64), nullable=False),
    sa.Column('started_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('ended_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('result', sa.String(length=10), nullable=True),
    sa.Column('transport_error_code', sa.String(length=60), nullable=True),
    sa.CheckConstraint("result IS NULL OR result IN ('sent', 'failed', 'unknown')", name='result_valid'),
    sa.ForeignKeyConstraint(['mail_message_id'], ['mail_messages.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_send_attempts_mail_message_id'), 'send_attempts', ['mail_message_id'], unique=False)
    op.create_index('uq_send_attempt_active', 'send_attempts', ['mail_message_id'], unique=True, postgresql_where=sa.text('ended_at IS NULL'))


def downgrade() -> None:
    op.drop_index('uq_send_attempt_active', table_name='send_attempts', postgresql_where=sa.text('ended_at IS NULL'))
    op.drop_index(op.f('ix_send_attempts_mail_message_id'), table_name='send_attempts')
    op.drop_table('send_attempts')
    op.drop_index('uq_mail_outbound_message_id', table_name='mail_messages', postgresql_where=sa.text("direction = 'outbound'"))
    op.drop_index('ix_mail_ticket_created', table_name='mail_messages')
    op.drop_index(op.f('ix_mail_messages_internet_message_id'), table_name='mail_messages')
    op.drop_table('mail_messages')
    op.drop_index('ix_tickets_site_state_created', table_name='tickets')
    op.drop_index(op.f('ix_tickets_inquiry_id'), table_name='tickets')
    op.drop_table('tickets')
    op.drop_index(op.f('ix_sessions_account_id'), table_name='sessions')
    op.drop_table('sessions')
    op.drop_index('ix_inquiries_received_group', table_name='inquiries')
    op.drop_table('inquiries')
    op.drop_table('accounts')
    op.drop_table('member_sites')
    op.drop_table('form_submissions')
    op.execute('DROP SEQUENCE ticket_reference_seq')
