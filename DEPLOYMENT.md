# Vercel deployment handoff

**Live role update verified • 9 December 2026:** Administrator, Bookkeeper, Loan Officer and Member now have separate server-enforced permissions. Online counts: **21 Admin (owner + 20 samples), 20 Bookkeeper, 20 Loan Officer and 20 Member**. Owner credentials and existing financial history are preserved. Local verification: 90 tests and 19 browser checks; all 80 sample logins plus the owner were verified online.

For step-by-step commands, sample inputs, database choices and deployment settings, see the [complete Taglish local setup, testing and deployment guide](LOCAL_SETUP_AND_DEPLOYMENT.md).

**Live since 6 December 2026:** [elec4-cs21-cooperative-loan.vercel.app](https://elec4-cs21-cooperative-loan.vercel.app), Python 3.14 + Flask on Vercel Hobby, with a Turso-engine database on the free Starter plan. Both runtime and database are in Singapore. Paid Turso overages are disabled. Local SQLite remains separate. This update separates Bookkeeper and Loan Officer permissions, retains Administrator oversight and restricts members to their own records. Xendit sandbox credentials and real provider transaction proof are still pending.

## Current account and maintenance details

- Vercel project: `leejit-romero-s-projects/elec4-cs21-cooperative-loan`; GitHub repository connected, root `./`, production branch `main`.
- Turso organization: `leejitromero`; group `coop-ledger`; database `elec4-cs21-cooperative-loan`; engine `tursodb`; region `aws-ap-southeast-1`.
- Original cloud bootstrap started empty. The requested hosted presentation dataset was later added once: 20 sample Administrators plus the preserved owner, 20 Bookkeepers, 20 Loan Officers, 20 Members and at least 20 records per main table. Owner account is personalized as Jit Lee S. Romero; current login matches updated private `instance/admin-credentials.txt` and Downloads/admin-credentials.txt; sample logins are private in Downloads/CoopLedger_Sample_Accounts.txt. Fresh ZIP installs create a different local password. Never commit or publicly show passwords.
- Production settings are in Vercel Environment Variables. The session key, database token and admin password are sensitive values. The owner explicitly authorized their transfer. An ignored local recovery copy is `instance/cloud-production.env`; do not copy it into the deployed source or public repository.
- The application database token was issued for 365 days on 6 December 2026. Before expiry, issue a replacement for this database, update `TURSO_AUTH_TOKEN` in Vercel and the private recovery copy, redeploy and verify `/health` plus login. Do not regenerate `FLASK_SECRET` during routine redeploys.
- `vercel.json` allows automatic Git deployments only from `main`. Review and merge changes through genuine member review. Other branches need a separate preview database before preview deployments are enabled; production secrets are only configured for Production.
- `.vercelignore` excludes private files from CLI uploads. On this Windows machine, Vercel could not scan an ignored cache folder; the first deployment therefore used an isolated source-only copy made from tracked files. Normal Git-based deployments do not need that local copy.

Actual verification and live screenshots: [deployment-results.json](docs/deployment-results.json), [login](loan_app/static/evidence/live-login.png), [desktop](loan_app/static/evidence/live-desktop.png), [phone](loan_app/static/evidence/live-mobile.png). The following steps explain how to reproduce or maintain the setup; they do not mean the current deployment still needs initial provisioning.

## 1. Verify the project locally

Run from the project folder with its virtual environment active:

```powershell
python -m pip install -r requirements.txt
python -m pip install pytest==9.2.0
python -m unittest discover -s tests -v
python -m pytest -q
python -m scripts.preflight
python -m scripts.smoke_server
python -m scripts.vercel_build
```

The smoke check exercises the actual local Waitress entry point. Vercel imports `app` from `app.py` itself; it does not run Waitress. The asset build copies existing CSS/JS/screenshots into generated `public/static/` for Vercel's CDN. This directory is ignored by Git and the handoff ZIP; do not maintain a second copy of the assets manually.

## 2. Create the GitHub repository

Use the dedicated repository [https://github.com/leejitromero/elec4-cs21-cooperative-loan](https://github.com/leejitromero/elec4-cs21-cooperative-loan), add actual contributors and push from this project folder. The application is at the repository root. For this dedicated repository, leave Vercel Root Directory at the repository root (`./`); do not enter `elec4-cs21`. Keep `.gitignore`: credentials, runtime databases, `.venv`, generated assets and caches stay outside Git. CI includes unittest, pytest, asset preparation and local production smoke checks. Each teammate must use their own account and authentic commits.

## 3. Provision persistent hosted storage first

Vercel Functions have temporary files, so a local SQLite file in `/tmp` cannot be the authoritative cooperative ledger. The app refuses Vercel startup without configured remote storage. It never resets or reseeds the database during a Vercel cold start.

1. Create your own Turso account and check the current free-plan limits. For this pinned `turso-serverless` driver, create a **Turso-engine database**, not a legacy libSQL database. Enable Turso DB in the owner's organization settings first; the actual account initially rejected database creation until this was enabled. The provider's CLI option is `turso db create YOUR-DATABASE-NAME --tursodb`; the cloud dashboard may offer the engine selection instead.
2. Obtain its database URL and database auth token from your own account. Keep both private.
3. On your local machine, copy `.env.example` to `.env`. Fill `TURSO_DATABASE_URL`, `TURSO_AUTH_TOKEN`, `ADMIN_EMAIL` and `ADMIN_PASSWORD`. Choose a stable admin password of 10–128 characters. Leave `VERCEL` unset locally. Do not send the values in chat or commit the file.
4. With the remote settings present, run `python -m scripts.seed`. This initializes the remote schema and one admin, with zero operational records. It reports counts without printing passwords.
5. Run `python -m scripts.preflight`. Confirm one administrator, database integrity and manual admin login. Open the app locally against the remote database and register the intended member accounts. Temporarily remove the remote settings from your local environment when you want to return to your original local SQLite database.

Initial cloud bootstrap uses ADMIN_EMAIL and ADMIN_PASSWORD. Changing those values afterward does **not** change stored password hashes. When explicitly rotating the owner credentials, update the stored account hash, private credential file and Vercel production settings together. This project's owner and sample credentials were subsequently changed at the user's request; financial records and account IDs were preserved. New members use the initial password entered during registration. Normal bootstrap does not generate sample records. The optional local presentation dataset is documented in README section 12; do not confuse local sample counts with the hosted database counts.

The pinned official driver speaks SQL over HTTP, with a bounded 10-second transport and no automatic write retries. An uncertain network failure asks you to refresh the ledger before resubmitting. Actual cloud compatibility was checked against this account: schema initialization, rollback, login and all core ledger actions passed. Write scenarios used a separate disposable database, removed afterward, so no verification fixtures entered the production ledger. Local mocks alone would not establish this connectivity.

## 4. Connect Vercel and set its environment

Import the GitHub repository into Vercel. Keep the Flask framework detection and the included `vercel.json`. It uses `app.py`, a maximum function duration of 60 seconds, and the asset build command. `.python-version` selects Python 3.14. Do not set `python serve.py` as a Vercel start command.

| Variable | Hosted value |
|---|---|
| `APP_ENV` | `production` |
| `FLASK_SECRET` | Stable random secret of at least 32 characters |
| `COOKIE_SECURE` | `true` |
| `LIVE_URL` | `https://elec4-cs21-cooperative-loan.vercel.app` for this deployment |
| `TURSO_DATABASE_URL` | Your provisioned database endpoint, e.g. `libsql://YOUR-DB.turso.io` |
| `TURSO_AUTH_TOKEN` | Your private database token |
| `ADMIN_EMAIL` | Exact administrator email used during provisioning |
| `ADMIN_PASSWORD` | Exact administrator password used during provisioning |
| `XENDIT_SECRET_KEY` | Your test key starting `xnd_development_`, when configured |
| `XENDIT_CALLBACK_TOKEN` | Your test webhook token, when configured |

Vercel supplies `VERCEL=1` automatically. Leave `DATABASE_PATH` unset there. Only the holiday cache uses temporary storage; it can be rebuilt safely. Add variables to the intended deployment environment, redeploy, then set the final `LIVE_URL` and redeploy again if necessary. Ensure the panel can access the deployment URL according to your Vercel access settings.

Official references: [Flask on Vercel](https://vercel.com/docs/frameworks/backend/flask), [Python runtime](https://vercel.com/docs/functions/runtimes/python), [Turso Python remote driver](https://github.com/tursodatabase/turso-docs/blob/main/sdk/python/quickstart.mdx), [current Turso pricing](https://turso.tech/pricing). Actual project verification is recorded separately in the linked deployment evidence.

## 5. Verify the actual live workflows

1. Open `/health`, manually log in as admin and confirm the intended dataset: a new provision starts empty; this live project already has its explicitly loaded presentation samples. After registration, verify the member login as well. Sign out between accounts. If submitting a dataset with the PDF minimums, separately verify 20+ users per actual role and 20+ main records on the actual presentation database; a clean workspace does not meet this quota.
2. Register a fictional member. Post share capital, then a withdrawal within its dated balance. Confirm its running balance and that it does not change loan payments.
3. Sign in as that member and submit a loan application. Sign in as officer, review the terms and approve it. Confirm exactly one linked loan. Reject another request with a reason and confirm no loan is created.
4. Preview amortization, post a test manual payment, and compare detail/report/CSV balances. Demonstrate invalid values and protected history. Use a separate member with no capital/application/loan history for deletion.
5. Open Reports & ledger and its Delinquent loans report. Check partial payments, historical cutoff, due-today exclusion and the dedicated CSV.
6. Run the sample pipeline; confirm 20 unique valid records, one duplicate and two invalid rows.
7. Check holidays and read the source label. A calculated calendar does not prove a successful live external call.
8. Complete an actual configured Xendit TEST checkout and inspect its verified ledger reference. Capture the section 7 proof.
9. Test the phone layout, light/dark architecture, comparison images, sign out and member isolation.
10. Redeploy or allow a fresh function instance, log in again and confirm the records from steps 2–5 remain in remote storage. Temporary local files are not evidence of durable storage.

## 6. Complete submission details

The actual URL is in README/repository About; hosted screenshots and sample quotas are verified. Add the URL to the class sheet, confirm individual contributions, complete genuine peer review and rehearse. The three supplied team names appear in app credits. No paid upgrade was needed. Turso engine opt-in and the Windows cache scan were resolved during setup. Xendit sandbox credentials and actual provider evidence remain pending; SIMULATED checkout fixtures do not satisfy that proof requirement.

Hosted samples were loaded with `scripts.seed.seed_hosted_samples`, after a verified private pre-load backup. Account IDs and financial history are preserved; names and credentials were subsequently updated at the user's explicit request. A repeated call does not duplicate or refill completed data; an interrupted pipeline phase resumes from saved checkpoints. The explicit CLI is `python -m scripts.seed --hosted-samples` with the intended remote settings already configured. Never reset/reseed the production ledger for routine deployments. Verification: 21 admins, 20 members, 20 capital entries, 27 applications, 20 loans/payments/checkout fixtures, 20 pipeline records and 20 actual pipeline runs.

For rollback, open this project's Vercel Deployments page and redeploy a previously verified source deployment to Production, then check `/health` and manual login. Keep the same database and stable session settings. Redeploying application code does not undo ledger writes; do not delete or reseed the hosted database as a rollback step. If a future code change alters the schema, prepare and verify its database backup and migration separately first.

## 7. Xendit sandbox setup and proof

This project implements the current [Payment Sessions hosted-checkout flow](https://docs.xendit.co/apidocs/create-session). Its API calls and callbacks have been unit tested with mocks. **No real Xendit transaction has been executed during this local build.**

1. Use your own Xendit account, switch to **Test Mode**, and create a test secret key. The application accepts only the `xnd_development_` prefix. Do not use production keys or real payment information.
2. Put `XENDIT_SECRET_KEY` and `XENDIT_CALLBACK_TOKEN` in the ignored `.env` locally or in the host's environment. Do not put them in GitHub, README, screenshots or chat.
3. Deploy the final Flask app on HTTPS and configure the Payment Session webhook notifications to `https://YOUR-REAL-HOST/xendit/webhook`. Consult the provider's current [webhook setup guide](https://docs.xendit.co/docs/payments-integration-setup) for the completed/expired events available in your account.
4. Restart the application. Open one approved loan as its member or as an administrator. The test checkout button shows the next installment's remaining amount computed from the stored loan schedule and payments.
5. Click **Open test checkout**. The server creates or resumes the pending test session. Finish the transaction only with the provider's sandbox tools. Card/e-wallet details stay on the provider's page.
6. The verified webhook triggers an independent status lookup. Only a matching COMPLETED provider session posts to the ledger. Refresh the detail page and confirm the `xendit_test` source and provider reference.
7. Repeat a provider notification: the unique reference must prevent a duplicate payment. Exercise cancellation/expiry; no payment should be posted. A browser redirect by itself never updates the ledger.

If the provider is slow, the request fails with a friendly message and does not assume success. A pending session blocks manual posting to that loan to avoid concurrent overcollection. Use **Verify pending checkout** to fetch its current state from Xendit. A confirmed expired/canceled session releases the manual-payment block; a confirmed completed session posts once through the same operation used by the webhook. ACTIVE remains pending. Provider verification failures return a retryable non-2xx response.

Capture the following **from your own deployed system** and link the files from README section 9:

- Pay button, correct next installment and visible test-mode note.
- Xendit-hosted sandbox checkout, with no secret visible.
- Confirmed member payment ledger, reduced balance and reference.
- `GET /api/loans/<id>/payment-requests` showing COMPLETED and `GET /api/loans/<id>/payments` showing the matching reference.
- Failure/cancellation/expiry behavior with no additional ledger credit.

Both the separate local presentation dataset and the current hosted samples include 20 `SIMULATED` request fixtures. These are only sample database rows. They were not sent to Xendit and must not be presented as proof of provider confirmation.

## Four-role maintenance release — prepared 9 December 2026

Completed on 9 December 2026 with explicit owner approval: verified private backup, rollback-only cloud schema rehearsal, full private-copy rehearsal, schema expansion, deployment, role-specific account upgrade and preservation audit. Live counts are 21 admin / 20 bookkeeper / 20 loan_officer / 20 member. The following steps document the repeatable maintenance procedure.

1. Preserve the current hosted schema/data in a private, verified backup. Rehearse the same migration on an isolated database. The schema upgrade uses SQLite's documented create/copy/drop/rename procedure inside one transaction; foreign-key enforcement is disabled only on the maintenance connection and checked before commit. This requires provider compatibility verification before applying it to the actual hosted `users` table.
2. Set the intended remote connection privately. Run `python -m scripts.seed --upgrade-roles --backup-confirmed` only as intentional maintenance after approval and backup. Existing hosted schemas are not migrated by a Vercel cold start. The explicit script expands the role constraint, retains user IDs/hashes and reclassifies the known 20 fictional officer accounts as `loan_officer`; creates 20 fictional bookkeepers and 20 sample administrators. Owner stays Admin. Existing members, capital, loans, applications, payments and their audit references are preserved.
3. Confirm role counts: admin 21 (owner + 20 samples), bookkeeper 20, loan_officer 20, member 20. Reconcile all financial rows with the backup and run `PRAGMA foreign_key_check`. Do not rerun financial sample loading to add these staff roles.
4. Deploy the verified code to the existing Vercel project with its existing private environment variables. Preserve the database token, session key and owner password.
5. Verify owner + every sample role login/logout, Bookkeeper registration/capital/payment, Member application/own-record restriction, Loan Officer approval/rejection, all staff reports and forbidden API mutations. Verify persistence. Use isolated fixtures for financial write scenarios.
6. Refresh the private Downloads account list and submission ZIP/PDF after actual hosted verification. The live release banner now records successful verification. Genuine member review and actual Xendit sandbox payment proof remain separate requirements.

Local sample data requires 80 users (20 per role); the existing hosted owner makes the hosted total 81. Normal fresh local work remains empty except for one Administrator; explicit sample scripts are the only sample-loading path.

Hosted checks passed all 80 sample logins plus the owner, per-role page/authorization/logout checks, and actual Chrome layouts at 390/768/1280px. Main remains unchanged pending real teammate review; this production release uses the verified feature commit. Production environment values and owner password were retained.


### Final handoff: account configuration and review

On 9 December 2026, the owner created a Xendit Test account and the two private TEST variables were configured on Vercel. An actual uncompleted checkout/status API probe passed. Follow section 14 of LOCAL_SETUP_AND_DEPLOYMENT.md to finish the Payment Session callbacks and actual success/failure/cancel proof. No completed provider payment is claimed.

All three group GitHub accounts now appear as contributors. PR #2 integrates the role update and the two teammate README commits; genuine independent review is pending. Review and merge PR #2 before using main for a new Production deployment. Follow section 19 of the complete guide for the clone/test/review sequence. Never deploy an old main snapshot over the verified roles release accidentally.


### Xendit TEST configuration and dashboard delivery

Xendit test credentials are configured privately in the existing Coop Ledger Vercel Production environment. The private local input file is Downloads/CoopLedger_Xendit_Test.env. Do not put these credentials back into the OneDrive project or a source archive. The receiver supports the dashboard's legacy data.id and current data.payment_session_id, rejects conflicting identifiers, and acknowledges authenticated unregistered delivery probes with ignored=true without a payment. Known sessions still require independent Xendit verification before posting and remain idempotent. Save the same /xendit/webhook URL for Payment Session Completed and Expired. Actual sandbox payment outcome proof is still required.
