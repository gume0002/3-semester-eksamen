"""US3: bookinger, lukkeårsager og bookingbekræftelser.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-09
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_unique_constraint('uq_ticket_identity', 'tickets', ['id', 'inquiry_id', 'member_site_id'])
    op.create_check_constraint(
        'close_reason_valid', 'tickets',
        "close_reason IS NULL OR close_reason IN ('no_booking', 'declined', 'customer_withdrew', 'booked_elsewhere')",
    )
    op.create_table('bookings',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('inquiry_id', sa.UUID(), nullable=False),
    sa.Column('ticket_id', sa.UUID(), nullable=False),
    sa.Column('member_site_id', sa.UUID(), nullable=False),
    sa.Column('arrival', sa.Date(), nullable=False),
    sa.Column('departure', sa.Date(), nullable=False),
    sa.Column('status', sa.String(length=20), nullable=False),
    sa.Column('confirmed_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('cancelled_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('official_registration_acknowledged', sa.Boolean(), nullable=False),
    sa.CheckConstraint("status IN ('confirmed', 'cancelled')", name='status_valid'),
    sa.CheckConstraint('departure > arrival', name='stay_has_night'),
    sa.CheckConstraint('official_registration_acknowledged', name='official_registration_required'),
    sa.CheckConstraint("(status = 'cancelled') = (cancelled_at IS NOT NULL)", name='cancelled_at_matches_status'),
    sa.ForeignKeyConstraint(['inquiry_id'], ['inquiries.id'], ),
    sa.ForeignKeyConstraint(['member_site_id'], ['member_sites.id'], ),
    sa.ForeignKeyConstraint(['ticket_id', 'inquiry_id', 'member_site_id'], ['tickets.id', 'tickets.inquiry_id', 'tickets.member_site_id'], name='fk_booking_ticket_identity'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('inquiry_id'),
    sa.UniqueConstraint('ticket_id')
    )
    op.create_index('ix_bookings_site_dates', 'bookings', ['member_site_id', 'arrival', 'departure'], unique=False)
    op.add_column('mail_messages', sa.Column('booking_id', sa.UUID(), nullable=True))
    op.add_column('mail_messages', sa.Column('booking_arrival', sa.Date(), nullable=True))
    op.add_column('mail_messages', sa.Column('booking_departure', sa.Date(), nullable=True))
    op.create_foreign_key(None, 'mail_messages', 'bookings', ['booking_id'], ['id'])
    op.create_index('uq_mail_booking_confirmation', 'mail_messages', ['ticket_id'], unique=True,
                    postgresql_where=sa.text("kind = 'booking_confirmation'"))


def downgrade() -> None:
    op.drop_index('uq_mail_booking_confirmation', table_name='mail_messages',
                  postgresql_where=sa.text("kind = 'booking_confirmation'"))
    op.drop_constraint('mail_messages_booking_id_fkey', 'mail_messages', type_='foreignkey')
    op.drop_column('mail_messages', 'booking_departure')
    op.drop_column('mail_messages', 'booking_arrival')
    op.drop_column('mail_messages', 'booking_id')
    op.drop_index('ix_bookings_site_dates', table_name='bookings')
    op.drop_table('bookings')
    op.drop_constraint('close_reason_valid', 'tickets', type_='check')
    op.drop_constraint('uq_ticket_identity', 'tickets', type_='unique')
