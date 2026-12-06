"""Apply independently verified session states to the immutable payment ledger."""
from .clock import today
from .domain import record_payment


def apply_verified_status(db, pending, status):
    existing = db.execute('SELECT 1 FROM payments WHERE reference=?', (pending['provider_id'],)).fetchone()
    if status == 'COMPLETED' and not existing:
        record_payment(db, pending['loan_id'], {'amount': pending['amount'], 'paid_on': today().isoformat(),
                       'reference': pending['provider_id'], 'notes': 'Verified Xendit TEST session'}, source='xendit_test')
    # A delayed expiry notification must never downgrade an already credited session.
    final_status = 'COMPLETED' if existing or status == 'COMPLETED' else status
    db.execute('UPDATE payment_requests SET status=? WHERE id=?', (final_status, pending['id']))
    return final_status
