"""Optional live integration check; deliberately separate from offline unittest."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import json
from app import app
from loan_app.db import admin_credentials, connect


def main():
    with app.app_context():credentials=admin_credentials()
    client=app.test_client()
    client.get('/login')
    with client.session_transaction() as session:token=session['csrf_token']
    response=client.post('/login',data={'email':credentials['email'],'password':credentials['password'],'csrf_token':token})
    if response.status_code != 302:raise SystemExit('Admin login failed. Check your local/hosting account settings.')
    with app.app_context(), connect() as db:row=db.execute('SELECT id FROM loans ORDER BY id LIMIT 1').fetchone()
    if row is None:raise SystemExit('Create and approve a loan before checking its collection calendar.')
    path=f'/api/loans/{row[0]}/calendar'
    response=client.get(path)
    proof={'checked_at':datetime.now(timezone(timedelta(hours=8))).isoformat(),
           'path':path,'status':response.status_code,'result':response.json}
    Path('docs/holiday-application-proof.json').write_text(json.dumps(proof,indent=2),encoding='utf-8')
    print(f'Application holiday endpoint: HTTP {response.status_code}')
    if response.status_code!=200:raise SystemExit(1)
    print(f'Annotated installments: {len(response.json["data"])}')
    print('Calendar mode: ' + ('calculated/stale fallback (clearly labeled)' if response.json.get('degraded') else 'live provider or fresh provider cache'))
    print('Proof saved without credentials: docs/holiday-application-proof.json')


if __name__ == '__main__':main()
