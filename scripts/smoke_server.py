"""Launch the real Waitress entry point with production settings on localhost."""
from pathlib import Path
import json
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import time
import requests


def main():
    root=Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory() as directory:
        with socket.socket() as listener:
            listener.bind(('127.0.0.1',0))
            port=listener.getsockname()[1]
        env=dict(os.environ,APP_ENV='production',FLASK_SECRET=secrets.token_hex(32),COOKIE_SECURE='true',
                 DATABASE_PATH=str(Path(directory)/'smoke.db'),PORT=str(port),
                 XENDIT_SECRET_KEY='',XENDIT_CALLBACK_TOKEN='')
        flags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0
        process=subprocess.Popen([sys.executable,'serve.py'],cwd=root,env=env,stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT,creationflags=flags)
        try:
            deadline=time.monotonic()+25
            while time.monotonic()<deadline:
                if process.poll() is not None:
                    raise RuntimeError('Waitress exited before becoming ready: '+process.stdout.read().decode('utf-8',errors='replace')[-1000:])
                try:
                    health=requests.get(f'http://127.0.0.1:{port}/health',timeout=1)
                    if health.status_code==200:break
                except requests.RequestException:
                    pass
                time.sleep(0.1)
            else:raise RuntimeError('Production server did not become ready within 25 seconds.')
            login=requests.get(f'http://127.0.0.1:{port}/login',timeout=5)
            private_login = 'data-password=' not in login.text and 'demo-login' not in login.text
            result={'status':'PASS' if health.json()=={'status':'ok'} and login.status_code==200
                    and 'Secure' in login.headers.get('Set-Cookie','') and private_login else 'FAIL',
                    'server':'Waitress / serve.py','environment':'production',
                    'health_status':health.status_code,'login_status':login.status_code,
                    'secure_session_cookie':'Secure' in login.headers.get('Set-Cookie',''),
                    'manual_login_without_password_exposure':private_login,
                    'scope':'Real local WSGI process; external hosting and provider accounts not exercised.'}
            print(json.dumps(result,indent=2))
            if result['status']!='PASS':raise SystemExit(1)
        finally:
            process.terminate()
            try:process.wait(timeout=10)
            except subprocess.TimeoutExpired:process.kill();process.wait(timeout=5)
            if process.stdout:process.stdout.close()


if __name__=='__main__':main()
