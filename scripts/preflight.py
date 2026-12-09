"""Check the local handoff, or validate required production account settings."""
from importlib.metadata import version, PackageNotFoundError
from pathlib import Path
from urllib.parse import urlparse
import argparse

from config import BASE_DIR


def inspect(app, deployment=False, presentation=False):
    from loan_app.db import connect
    from loan_app.domain import portfolio
    checks=[]

    def check(name, passed, detail):
        checks.append({'name':name,'status':'PASS' if passed else 'FAIL','detail':detail})

    for line in (BASE_DIR/'requirements.txt').read_text(encoding='utf-8').splitlines():
        if '==' not in line:continue
        name,required=line.split('==',1)
        try:installed=version(name)
        except PackageNotFoundError:installed='missing'
        check('Dependency '+name, installed==required, 'Installed version matches the lock.' if installed==required else 'Install requirements.txt.')
    for filename in ('docs/architecture.html','docs/pipeline.md','README.md','.env.example','vercel.json',
                     'loan_app/static/evidence/after-desktop.png','loan_app/static/evidence/after-mobile.png',
                     'loan_app/static/evidence/feature-before.png','loan_app/static/evidence/feature-after.png',
                     'data/raw/loans.csv','docs/test-results.txt','docs/browser-results.json'):
        check('File '+filename,(BASE_DIR/filename).is_file(),'Required handoff artifact.')
    with app.app_context(), connect() as db:
        check('Database integrity',db.execute('PRAGMA quick_check').fetchone()[0]=='ok','SQLite quick_check.')
        check('Foreign keys',not db.execute('PRAGMA foreign_key_check').fetchall(),'No orphaned records.')
        count=db.execute("SELECT COUNT(*) FROM users WHERE role='admin'").fetchone()[0]
        check('Administrator account',count>=1,'At least one administrator can manage the workspace.')
        if presentation:
            for role in ('admin','bookkeeper','loan_officer','member'):
                count=db.execute('SELECT COUNT(*) FROM users WHERE role=?',(role,)).fetchone()[0]
                check(role+' sample accounts',count>=20,f'{count} accounts; minimum 20 for the school presentation.')
            for table in ('members','share_entries','loan_applications','loans','payments','payment_requests','pipeline_records','pipeline_runs'):
                count=db.execute('SELECT COUNT(*) FROM '+table).fetchone()[0]
                check(table+' sample rows',count>=20,f'{count} rows; minimum 20 for the school presentation.')
        rows=portfolio(db)
        check('Ledger reconciliation',all(abs(r['total_repayable']-r['paid']-r['balance'])<0.005 for r in rows),
              'Contract totals reconcile with recorded payments and balance.')
    with app.test_client() as client:
        with client.get('/health') as response:check('Health endpoint',response.status_code==200,'Database-backed health check.')
        with client.get('/login') as response:check('Login page',response.status_code==200,'Templates and routes render.')
        with client.get('/api/loans') as response:check('Anonymous API restriction',response.status_code==401,'Private loan data requires authentication.')
    if deployment:
        parsed=urlparse(app.config['LIVE_URL'])
        check('Production mode',app.config['APP_ENV']=='production','Set APP_ENV=production.')
        check('Session secret',bool(app.secret_key) and len(app.secret_key)>=32,'Use a persistent FLASK_SECRET of at least 32 characters.')
        check('HTTPS cookies',app.config['SESSION_COOKIE_SECURE'],'Set COOKIE_SECURE=true.')
        check('Live URL',parsed.scheme=='https' and bool(parsed.hostname) and parsed.hostname not in {'localhost','127.0.0.1'},'Set the real HTTPS LIVE_URL.')
        check('Persistent Vercel database',bool(app.config.get('TURSO_DATABASE_URL')) and bool(app.config.get('TURSO_AUTH_TOKEN')),'Configure and provision the remote Turso database before Vercel deployment.')
        if app.config['XENDIT_SECRET_KEY'] or app.config['XENDIT_CALLBACK_TOKEN']:
            check('Xendit test key',app.config['XENDIT_SECRET_KEY'].startswith('xnd_development_'),'Configure the provider TEST secret key.')
            check('Xendit callback token',bool(app.config['XENDIT_CALLBACK_TOKEN']),'Configure the TEST webhook verification token.')
    return {'status':'PASS' if all(c['status']=='PASS' for c in checks) else 'FAIL',
            'scope':'presentation data' if presentation else 'deployment configuration' if deployment else 'clean workspace', 'checks':checks,
            'presentation_note':'A clean workspace does not meet the PDF sample-count requirement. Use --presentation to check the separate prepared dataset.',
            'external_verification':'A real host URL, sandbox transaction and authentic contributor history require the corresponding external accounts.'}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--deployment',action='store_true')
    parser.add_argument('--presentation',action='store_true',help='Check the separately prepared instance/presentation.db against the PDF minimum counts.')
    args=parser.parse_args()
    try:
        from app import app
        if args.presentation:
            from app import create_app
            path=BASE_DIR/'instance/presentation.db'
            if not path.is_file():raise RuntimeError('Prepare the separate dataset with python -m scripts.seed --samples first.')
            app=create_app({'DATABASE':path,'LOAD_SAMPLES':False,'TURSO_DATABASE_URL':'','TURSO_AUTH_TOKEN':''})
    except RuntimeError as error:
        print(f'FAIL: Application configuration — {error}')
        raise SystemExit(1) from None
    result=inspect(app,args.deployment,args.presentation)
    for check in result['checks']:print(f'{check["status"]}: {check["name"]} — {check["detail"]}')
    print(f'Overall {result["scope"]}: {result["status"]}')
    if not args.presentation:print(result['presentation_note'])
    if result['status']!='PASS':raise SystemExit(1)


if __name__=='__main__':main()
