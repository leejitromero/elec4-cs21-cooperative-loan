# Vercel deployment handoff

Target: Python + Flask on Vercel, with local SQLite for development and persistent SQLite-compatible Turso storage for the hosted ledger. **No public deployment or real provider transaction is claimed yet.** Bookkeepers and loan officers share the officer workspace; members have their own restricted workspace.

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

1. Create your own Turso account and check the current free-plan limits. For this pinned `turso-serverless` driver, create a **Turso-engine database**, not a legacy libSQL database. The provider's CLI option is `turso db create YOUR-DATABASE-NAME --tursodb`; the cloud dashboard may offer the engine selection instead.
2. Obtain its database URL and database auth token from your own account. Keep both private.
3. On your local machine, copy `.env.example` to `.env`. Fill `TURSO_DATABASE_URL`, `TURSO_AUTH_TOKEN`, `ADMIN_EMAIL` and `ADMIN_PASSWORD`. Choose a stable admin password of 10–128 characters. Leave `VERCEL` unset locally. Do not send the values in chat or commit the file.
4. With the remote settings present, run `python -m scripts.seed`. This initializes the remote schema and one admin, with zero operational records. It reports counts without printing passwords.
5. Run `python -m scripts.preflight`. Confirm one administrator, database integrity and manual admin login. Open the app locally against the remote database and register the intended member accounts. Temporarily remove the remote settings from your local environment when you want to return to your original local SQLite database.

Initial cloud bootstrap uses ADMIN_EMAIL and ADMIN_PASSWORD. Changing those values afterward does **not** change stored password hashes. Keep the original values consistent between provisioning and Vercel. New members use the initial password entered during registration. Normal bootstrap does not generate sample records. The optional local presentation dataset is documented in README section 12; do not confuse local sample counts with the hosted database counts.

The pinned official driver speaks SQL over HTTP, with a bounded 10-second transport and no automatic write retries. An uncertain network failure asks you to refresh the ledger before resubmitting. Live compatibility, latency and persistence must still be checked against your actual database; local mocks are not proof of cloud connectivity.

## 4. Connect Vercel and set its environment

Import the GitHub repository into Vercel. Keep the Flask framework detection and the included `vercel.json`. It uses `app.py`, a maximum function duration of 60 seconds, and the asset build command. `.python-version` selects Python 3.14. Do not set `python serve.py` as a Vercel start command.

| Variable | Hosted value |
|---|---|
| `APP_ENV` | `production` |
| `FLASK_SECRET` | Stable random secret of at least 32 characters |
| `COOKIE_SECURE` | `true` |
| `LIVE_URL` | Actual HTTPS address assigned by Vercel |
| `TURSO_DATABASE_URL` | Your provisioned database endpoint, e.g. `libsql://YOUR-DB.turso.io` |
| `TURSO_AUTH_TOKEN` | Your private database token |
| `ADMIN_EMAIL` | Exact administrator email used during provisioning |
| `ADMIN_PASSWORD` | Exact administrator password used during provisioning |
| `XENDIT_SECRET_KEY` | Your test key starting `xnd_development_`, when configured |
| `XENDIT_CALLBACK_TOKEN` | Your test webhook token, when configured |

Vercel supplies `VERCEL=1` automatically. Leave `DATABASE_PATH` unset there. Only the holiday cache uses temporary storage; it can be rebuilt safely. Add variables to the intended deployment environment, redeploy, then set the final `LIVE_URL` and redeploy again if necessary. Ensure the panel can access the deployment URL according to your Vercel access settings.

Official references: [Flask on Vercel](https://vercel.com/docs/frameworks/backend/flask), [Python runtime](https://vercel.com/docs/functions/runtimes/python), [Turso Python remote driver](https://github.com/tursodatabase/turso-docs/blob/main/sdk/python/quickstart.mdx), [current Turso pricing](https://turso.tech/pricing). These describe platform behavior; they do not establish a completed deployment for this project.

## 5. Verify the actual live workflows

1. Open `/health`, manually log in as admin and confirm the clean initial state. After registration, verify the member login as well. Sign out between accounts. If submitting a dataset with the PDF minimums, separately verify 20+ users per actual role and 20+ main records on the actual presentation database; a clean workspace does not meet this quota.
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

Put the actual HTTPS URL in README, repository About and the class sheet. Add confirmed contributors and actual hosted screenshots. The initial successful Python 3.11/3.14 CI run is linked from README section 13. Record limits encountered on your own Vercel/Turso plan; none have been encountered by this local build because it has not been deployed. Rehearse on the public URL. External accounts, real cloud connectivity and sandbox proof remain pending until you perform these steps.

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

The optional separate presentation dataset includes 20 `SIMULATED` request fixtures. These are only sample database rows. They were not sent to Xendit and must not be presented as proof of provider confirmation.
