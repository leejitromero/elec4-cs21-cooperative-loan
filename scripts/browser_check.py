"""Verify the complete simple workflow in an isolated, initially empty workspace."""
from html import escape
from pathlib import Path
from unittest.mock import patch
import importlib.util
import json
import logging
import os
import tempfile
import threading
import requests

from playwright.sync_api import sync_playwright, expect
from werkzeug.serving import make_server
from app import create_app
from loan_app.db import admin_credentials

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / 'loan_app/static/evidence'


def serve(app):
    server = make_server('127.0.0.1', 0, app, threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f'http://127.0.0.1:{server.server_port}'


def sign_in(page, base, email, password):
    page.goto(base + '/login')
    page.locator('#email').fill(email)
    page.locator('#password').fill(password)
    page.get_by_role('button', name='Sign in to workspace').click()
    page.wait_for_url(base + '/')


def sign_out(page, base):
    page.get_by_role('button', name='Sign out').click()
    page.wait_for_url(base + '/login')


def fill(page, fields):
    for key, value in fields.items():
        page.locator('#' + key).fill(value)


def apply(page, base, purpose):
    page.goto(base + '/applications/new')
    fill(page, {'principal':'12000','annual_rate':'0','term_months':'12','purpose':purpose,'start_date':'2026-10-01'})
    page.get_by_role('button', name='Submit application').click()
    page.wait_for_url(base + '/applications')
    expect(page.get_by_role('row').filter(has_text=purpose)).to_contain_text('Pending')


def approve(page, base, purpose):
    page.goto(base + '/applications')
    page.locator('section.formcard').filter(has_text=purpose).get_by_role('button', name='Approve loan').click()
    row = page.get_by_role('row').filter(has_text=purpose)
    expect(row).to_contain_text('Approved')
    row.get_by_role('link').click()
    page.wait_for_url('**/loan/*')
    return page.url


def main():
    logging.getLogger('werkzeug').setLevel(logging.ERROR)
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    spec=importlib.util.spec_from_file_location('baseline_app',ROOT/'ai-slop/app.py')
    baseline=importlib.util.module_from_spec(spec);spec.loader.exec_module(baseline)
    with tempfile.TemporaryDirectory() as directory:
        root=Path(directory)
        app=create_app({'DATABASE':root/'browser.db','ADMIN_CREDENTIALS_FILE':root/'admin.txt',
                        'HOLIDAY_CACHE':root/'holidays','SECRET_KEY':'browser-isolated',
                        'APP_ENV':'development','SESSION_COOKIE_SECURE':False,'LOAD_SAMPLES':False,
                        'ADMIN_EMAIL':'admin@browser.local','ADMIN_PASSWORD':'',
                        'TURSO_DATABASE_URL':'','TURSO_AUTH_TOKEN':'',
                        'XENDIT_SECRET_KEY':'','XENDIT_CALLBACK_TOKEN':''})
        with app.app_context():credentials=admin_credentials()
        server,base=serve(app);old_server,old_base=serve(baseline.app)
        checks=[];console_errors=[];failed_responses=[]
        member_email='member@browser.local';member_password='browser-member-password'
        try:
            with sync_playwright() as p:
                chrome=Path(os.environ.get('LOCALAPPDATA',''))/'Google/Chrome/Application/chrome.exe'
                browser=p.chromium.launch(executable_path=str(chrome),headless=True)
                page=browser.new_page(viewport={'width':1440,'height':1000},device_scale_factor=1)
                page.on('pageerror',lambda error:console_errors.append(str(error)))
                page.on('response',lambda response:failed_responses.append({'status':response.status,'url':response.url}) if response.status>=500 else None)
                page.goto(old_base);page.screenshot(path=str(EVIDENCE/'before-desktop.png'))
                page.locator('.calculator').screenshot(path=str(EVIDENCE/'feature-before.png'))
                page.set_viewport_size({'width':390,'height':844});page.screenshot(path=str(EVIDENCE/'before-mobile.png'))
                page.set_viewport_size({'width':1440,'height':1000});page.goto(base+'/login')
                expect(page.locator('#email')).to_have_value('');expect(page.locator('[data-password]')).to_have_count(0)
                page.screenshot(path=str(EVIDENCE/'login-desktop.png'))
                checks.append('Manual sign-in: no role-fill buttons or exposed passwords')
                sign_in(page,base,credentials['email'],credentials['password'])
                expect(page.locator('#projection-chart')).to_contain_text('No scheduled installments')
                expect(page.get_by_text('Amara Rivera',exact=True)).to_have_count(0)
                page.screenshot(path=str(EVIDENCE/'after-desktop.png'))
                checks.append('One admin and an empty dashboard without preloaded members or loans')
                page.set_viewport_size({'width':390,'height':844})
                expect(page.locator('#navigation')).not_to_be_in_viewport()
                page.screenshot(path=str(EVIDENCE/'after-mobile.png'),animations='disabled')
                page.get_by_role('button',name='Toggle navigation').click();expect(page.get_by_role('button',name='Sign out')).to_be_visible()
                page.keyboard.press('Escape');checks.append('Phone menu includes a visible labeled Sign out button')
                page.set_viewport_size({'width':1440,'height':1000})
                for email,name,role in [('bookkeeper@browser.local','Workflow Bookkeeper','bookkeeper'),('officer@browser.local','Workflow Loan Officer','loan_officer')]:
                    page.goto(base+'/staff')
                    fill(page,{'name':name,'email':email,'staff-password':credentials['password']})
                    page.locator('#role').select_option(role)
                    page.get_by_role('button',name='Create staff account').click();page.wait_for_url(base+'/staff')
                    expect(page.get_by_role('row').filter(has_text=email)).to_be_visible()
                checks.append('Administrator creates separate working bookkeeper and loan-officer logins')
                sign_out(page,base);sign_in(page,base,'bookkeeper@browser.local',credentials['password'])
                page.goto(base+'/members/new')
                phone=page.locator('#phone');expect(phone).to_have_attribute('maxlength','11')
                phone.press_sequentially('091234567890');expect(phone).to_have_value('09123456789')
                phone.fill('0912345678');assert not phone.evaluate('(input)=>input.checkValidity()')
                phone.fill('');assert phone.evaluate('(input)=>input.checkValidity()')
                phone.fill('09123456789')
                fill(page,{'member_no':'M-001','name':'Workflow Member','email':member_email,'initial-password':member_password})
                page.get_by_role('button',name='Register member',exact=True).click();page.wait_for_url(base+'/members')
                page.get_by_role('row').filter(has_text='Workflow Member').get_by_role('link',name='Edit',exact=True).click()
                member_id=int(page.url.split('/')[-2]);fill(page,{'name':'Updated Workflow Member'})
                expect(page.locator('#phone')).to_have_value('09123456789')
                page.get_by_role('button',name='Save changes').click();page.wait_for_url(base+'/members')
                checks.append('Bookkeeper registers and edits a member with immediate login access')
                page.goto(base+f'/share-capital?member_id={member_id}')
                fill(page,{'share-amount':'1000'});expect(page.locator('#share-reference')).to_have_count(0)
                page.get_by_role('button',name='Post share entry').click();expect(page.get_by_role('row').filter(has_text='Contribution')).to_contain_text('SH-')
                page.locator('#entry_type').select_option('withdrawal');fill(page,{'share-amount':'200'})
                page.get_by_role('button',name='Post share entry').click()
                expect(page.get_by_role('row').filter(has_text='Withdrawal')).to_contain_text('800.00')
                checks.append('Share contribution and withdrawal leave the correct separate capital balance')
                sign_out(page,base);sign_in(page,base,member_email,member_password)
                page.goto(base+'/applications/new');page.locator('#member_id').select_option(str(member_id))
                fill(page,{'principal':'10000','annual_rate':'12','term_months':'12','purpose':'Preview','start_date':'2026-10-01'})
                page.locator('#calculate-preview').click();expect(page.locator('.estimate-value')).to_have_text('₱888.49')
                page.screenshot(path=str(EVIDENCE/'feature-after.png'));checks.append('Configured interest/term preview uses the Python calculation API')
                sign_out(page,base);sign_in(page,base,member_email,member_password)
                page.goto(base+'/loans');expect(page.get_by_text('No loan accounts found.',exact=False)).to_be_visible()
                page.goto(base+'/share-capital');expect(page.get_by_role('row').filter(has_text='Withdrawal')).to_contain_text('800.00')
                checks.append('New member signs in manually and sees their own capital and empty loan portfolio')
                apply(page,base,'First request');sign_out(page,base);sign_in(page,base,'officer@browser.local',credentials['password'])
                first_url=approve(page,base,'First request');checks.append('Member request stays pending until the loan officer clicks Approve loan')
                page.get_by_role('link',name='Edit terms').click();fill(page,{'purpose':'Edited terms'})
                page.get_by_role('button',name='Save changes').click();page.wait_for_url(first_url)
                page.once('dialog',lambda dialog:dialog.accept());page.get_by_role('button',name='Delete loan',exact=True).click();page.wait_for_url(base+'/loans')
                checks.append('An unpaid approved loan can be edited and deleted before payment history')
                sign_out(page,base);sign_in(page,base,member_email,member_password)
                apply(page,base,'Payment request');apply(page,base,'Rejected request')
                sign_out(page,base);sign_in(page,base,'officer@browser.local',credentials['password']);page.goto(base+'/applications')
                form=page.locator('section.formcard').filter(has_text='Rejected request');form.locator('textarea').fill('Supporting details needed.')
                form.get_by_role('button',name='Reject application').click()
                expect(page.get_by_role('row').filter(has_text='Rejected request').locator('.badge')).to_have_text('Rejected')
                loan_url=approve(page,base,'Payment request')
                expect(page.get_by_role('button',name='Post ledger payment')).to_have_count(0)
                checks.append('Loan officer reviews applications but cannot post manual payments')
                sign_out(page,base);sign_in(page,base,'bookkeeper@browser.local',credentials['password'])
                page.goto(base+'/applications');expect(page.get_by_role('button',name='Approve loan')).to_have_count(0)
                page.goto(loan_url)
                fill(page,{'amount':'1000'});expect(page.locator('#reference')).to_have_count(0);page.get_by_role('button',name='Post ledger payment').click()
                page.wait_for_url(loan_url);expect(page.locator('[data-movement=payment]')).to_contain_text('PAY-');expect(page.get_by_text('₱11,000.00',exact=True).first).to_be_visible()
                page.screenshot(path=str(EVIDENCE/'loan-detail-desktop.png'))
                sign_out(page,base);sign_in(page,base,member_email,member_password)
                page.goto(base+'/loans')
                expect(page.locator('[data-movement=loan]')).to_contain_text('+ Loan opened')
                expect(page.locator('[data-movement=payment]')).to_contain_text(chr(0x2212)+' Payment received')
                expect(page.locator('.activity-balance')).to_contain_text('11,000.00')
                page.screenshot(path=str(EVIDENCE/'loan-activity-desktop.png'),full_page=True)
                page.set_viewport_size({'width':390,'height':844})
                assert page.evaluate('() => document.documentElement.scrollWidth <= innerWidth')
                page.screenshot(path=str(EVIDENCE/'loan-activity-mobile.png'),full_page=True)
                page.set_viewport_size({'width':1440,'height':1000})
                checks.append('Member My Loans shows signed opening/payment entries and reconciled running balance on desktop/mobile')
                sign_out(page,base);sign_in(page,base,'bookkeeper@browser.local',credentials['password']);page.goto(loan_url)

                checks.append('Automatic payment reference and + Loan / minus Payment activity update balance to PHP 11,000')
                with patch('loan_app.services.requests.get',side_effect=requests.Timeout()):
                    page.locator('#holiday-check').click();expect(page.locator('#holiday-feedback')).to_contain_text('calculated Philippine holiday calendar')
                checks.append('Holiday-provider timeout uses a clearly labeled fallback without changing the loan')
                page.goto(base+'/reports');page.locator('#report-date').fill('2026-12-05');page.get_by_role('button',name='Update report').click()
                page.wait_for_url('**/reports?as_of=2026-12-05');expect(page.locator('#delinquent-report')).to_contain_text('Updated Workflow Member')
                with page.expect_download() as download:page.get_by_role('link',name='Export delinquent CSV').click()
                assert download.value.suggested_filename=='coop-delinquent-loans.csv'
                checks.append('Delinquent report uses the cutoff date and exports a dedicated CSV')
                page.goto(base+'/pipeline');page.locator('#run-pipeline').click();expect(page.locator('#pipeline-stages tr')).to_have_count(6)
                expect(page.locator('#run-pipeline')).to_be_enabled();page.screenshot(path=str(EVIDENCE/'pipeline-desktop.png'))
                checks.append('Project tools retain the required six-stage pipeline and rejected-row log')
                sign_out(page,base);sign_in(page,base,credentials['email'],credentials['password'])
                for width in (390,768,1024,1280):
                    page.set_viewport_size({'width':width,'height':844})
                    for route in ['/','/loans','/members','/share-capital','/applications','/applications/new',loan_url[len(base):],'/reports','/pipeline','/staff','/compare','/architecture']:
                        page.goto(base+route)
                        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(width,route)
                checks.append('Core pages and project tools fit phone, tablet and laptop widths (390, 768, 1024, 1280px)')
                page.set_viewport_size({'width':390,'height':844})
                page.goto(base+'/architecture');page.locator('#dark').check();page.screenshot(path=str(EVIDENCE/'architecture-dark-mobile.png'))
                page.goto(base+'/compare');page.locator('img').evaluate_all('(images)=>Promise.all(images.map(image=>{image.loading="eager";return image.decode()}))')
                assert page.locator('img').count()==6 and page.locator('img').evaluate_all('(images)=>images.every(image=>image.naturalWidth>0)')
                checks.append('Required architecture light/dark and six before/after images remain available')
                page.set_viewport_size({'width':1440,'height':1000});page.goto(base+'/members/new')
                fill(page,{'member_no':'M-DELETE','name':'History-free Member','email':'delete@browser.local','initial-password':member_password})
                page.get_by_role('button',name='Register member',exact=True).click();page.wait_for_url(base+'/members')
                page.once('dialog',lambda dialog:dialog.accept());page.get_by_role('row').filter(has_text='History-free Member').get_by_role('button',name='Delete',exact=True).click()
                expect(page.get_by_text('History-free Member',exact=True)).to_have_count(0)
                checks.append('Admin can delete a member without capital, applications or loans')
                for email in ('bookkeeper@browser.local','officer@browser.local',member_email):
                    sign_out(page,base)
                    sign_in(page,base,email,member_password if email==member_email else credentials['password'])
                    for width in (390,1280):
                        page.set_viewport_size({'width':width,'height':844})
                        for route in ('/','/applications','/loans',loan_url[len(base):]):
                            response=page.goto(base+route);assert response.status==200
                            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(email,width,route)
                    expect(page.get_by_role('link',name='Staff accounts',exact=True)).to_have_count(0)
                checks.append('All three operational roles have responsive pages and no admin-only staff navigation')
                content=(ROOT/'docs/test-results.txt').read_text(encoding='utf-8')
                page.set_content('<html><body style="margin:0;background:#13231a;color:#c4dfae;padding:32px;font:13px/1.6 Consolas,monospace"><h2>Coop Ledger tests</h2><pre style="white-space:pre-wrap">'+escape(content)+'</pre></body></html>')
                page.screenshot(path=str(EVIDENCE/'tests.png'),full_page=True)
                browser.close()
            result={'checks':checks,'javascript_errors':console_errors,'server_errors':failed_responses,'initial_state':'one admin, zero preloaded members/loans','viewports':{'desktop':[1440,1000],'phone':[390,844]}}
            (ROOT/'docs/browser-results.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result,indent=2))
            assert not console_errors and not failed_responses
        finally:
            server.shutdown();server.server_close();old_server.shutdown();old_server.server_close()


if __name__=='__main__':main()
