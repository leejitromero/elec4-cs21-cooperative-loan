# Coop Ledger

**Live role update verified • 9 December 2026:** Administrator, Bookkeeper, Loan Officer and Member now have separate server-enforced permissions. Online counts: **21 Admin (owner + 20 samples), 20 Bookkeeper, 20 Loan Officer and 20 Member**. Owner credentials and existing financial history are preserved. Local verification: 90 tests and 19 browser checks; all 80 sample logins plus the owner were verified online.
## Complete Local Setup, Testing, Usage and Deployment Guide

**ELEC4 • Cooperative Loan Amortization and Member Ledger**  
**Taglish guide • Checked: 9 December 2026**

Prepared for **Jit Lee S. Romero, Kentwinsley R. Maravilla, and Cristopher T. Domantay**.

Ito ang practical guide ninyo mula pagbukas ng project hanggang local testing at online deployment. Basado ito sa actual source code at original ELEC4 requirements PDF. Ang school requirements ay galing sa PDF; ang account, hosting at project instructions dito ay para sa current Coop Ledger implementation.

## 1. Mabilis na sagot: ano ang bubuksan?

| Gusto mong gawin | Gamitin |
|---|---|
| Gamitin ang existing online system | https://elec4-cs21-cooperative-loan.vercel.app |
| Patakbuhin ang local copy | Project folder → `START.bat`, o manual commands sa section 4 |
| Mag-login online bilang owner | Private `Downloads/admin-credentials.txt` |
| Mag-login sa fresh local install | Generated `instance/admin-credentials.txt` sa install na iyon |
| Mag-practice gamit ang 20+ sample records | Separate local presentation database; section 7 |
| Mag-test ng code | Commands sa section 8 |
| Mag-update ng existing website | Existing Vercel project; section 13 |
| Mag-setup mula umpisa | GitHub → Turso → database provisioning → Vercel; sections 11–12 |

**Current project folder sa computer na ito:**

```text
C:\Users\leeji\OneDrive\Desktop\ELEC-3_4-FINAL-CASE\elec4-cs21
```

Ang folder na ito ang buksan sa VS Code. Dapat kita agad ang `app.py`, `requirements.txt`, `START.bat` at `loan_app/`. ELEC4 lang ang sakop ng guide na ito. Kapag nasa ibang computer o ibang folder, palitan ang path sa commands.

**Simple system flow:** Bookkeeper registers member → Member submits application → Loan Officer approves/rejects → Approved loan gets schedule → Payment is posted → Balance and delinquency report update → Sign out.

## 2. Ano ang ginagamit natin, at para saan?

| Tool / website | Purpose | Kailangan para saan? |
|---|---|---|
| Python 3.14 | Programming language at runtime ng project | Local run; Vercel runtime is selected by `.python-version` |
| Flask | Web pages, login, REST API and request handling | Installed by pip |
| VS Code + PowerShell | Edit source and run commands | Local development |
| Chrome | Use the system and run the browser-check script | Local browser automation uses installed Chrome |
| SQLite via Python `sqlite3` | Local database saved as one file | Normal local development; built into Python |
| Git + GitHub | Source history, teammates, pull requests, automated checks | Collaboration and Git-based deployment |
| Vercel — https://vercel.com | Hosts the Flask web application | Online access |
| Turso — https://turso.tech | Persistent hosted database | Online records shared across users |
| Nager.Holidays API | Philippine holiday lookup | External API demonstration; needs internet |
| Xendit — https://dashboard.xendit.co | Hosted TEST payment checkout | Required sandbox payment demonstration |
| unittest + pytest | Check calculations, validation, permissions, API and integrations | Automated tests |
| Playwright | Runs real browser actions and responsive checks | Optional full local browser verification |
| Waitress | Runs a local WSGI server for production-style smoke testing | `serve.py`; Vercel imports `app.py` directly |

**Walang kailangang XAMPP, MySQL, phpMyAdmin, PostgreSQL server o Node.js para patakbuhin itong ELEC4 app.** Vercel dashboard deployment works without installing a local Vercel CLI. Optional lang ang Postman; puwedeng browser at built-in tests ang gamitin sa API.

## 3. Intindihin muna ang tatlong database mode

| Mode | Saan ang data? | Kailan gagamitin? |
|---|---|---|
| Normal local SQLite | `instance/cooperative.db`, unless `DATABASE_PATH` overrides it | Manual local work and practice |
| Local presentation SQLite | `instance/presentation.db` | Required 20+ sample accounts/records without replacing normal local data |
| Online Turso | Provisioned hosted database | Existing Vercel website and shared online presentation |

**Hindi automatic nagsi-sync ang local SQLite at online Turso.** Kapag nagdagdag ka ng member sa localhost, hindi iyon lalabas online. Kapag fresh extract ang ZIP, iba rin ang generated local admin password nito.

Important: kapag may `TURSO_DATABASE_URL` at token ang running app, remote Turso ang pipiliin nito kahit may `DATABASE_PATH`. Kaya blank ang remote settings sa local-only testing. Ang `.env` ay private configuration file; ang `instance/cloud-production.env` ay private recovery file at hindi automatic na local configuration.

Vercel's temporary filesystem is not used as the permanent ledger. Turso ang may financial records; temporary holiday cache lang ang puwedeng mawala at mabuo ulit. Walang automatic sample reload sa bawat login/restart/deploy.

## 4. Paano patakbuhin locally

### A. Pinakamadaling paraan sa existing computer

1. Confirm na ang local `.env`, kung meron, ay development mode at blank ang Turso settings. Gamitin ang manual local-only block below kung hindi sigurado.
2. Double-click `START.bat` sa ELEC4 folder.
3. Hihintayin nitong ma-install ang runtime packages at pumasa ang unittest checks bago mag-start.
4. Buksan ang **http://127.0.0.1:5001** sa Chrome. Keep the terminal open.
5. Para huminto: balik sa terminal → **Ctrl+C**. Kapag may pause prompt, press any key.

Sa unang run, kailangan ng internet para ma-download ang Python packages. Kapag installed na, core manual member/loan/payment functions can run locally without an external payment service. Holiday live lookup and hosted checkout need internet.

### B. Manual setup sa fresh computer / extracted ZIP

Install Python 3.14 from https://www.python.org/downloads/ and VS Code from https://code.visualstudio.com/. Open the project folder, then **Terminal → New Terminal → PowerShell**. Check Python:

```powershell
py -3.14 --version
```

Pumunta sa folder at gumawa ng virtual environment **kung wala pa**:

```powershell
cd "C:\Users\leeji\OneDrive\Desktop\ELEC-3_4-FINAL-CASE\elec4-cs21"
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pip check
```

Expected: installed dependencies; `pip check` reports no broken requirements. `requirements-dev.txt` includes runtime dependencies plus pytest and browser-testing packages. For normal use only, `requirements.txt` is enough. Keep the included pinned versions.

If `py` is unavailable but Python is installed, run `python --version` and use the matching executable. A copied `.venv` may stop working after moving folders; rebuild that environment from requirements while preserving `instance/`.

### C. Force local-only mode, then start

Run this in the same PowerShell terminal. These overrides apply to that terminal and its child process; they do not edit or rotate the online credentials.

```powershell
$env:APP_ENV = 'development'
$env:COOKIE_SECURE = 'false'
$env:VERCEL = ''
$env:TURSO_DATABASE_URL = ''
$env:TURSO_AUTH_TOKEN = ''
$env:XENDIT_SECRET_KEY = ''
$env:XENDIT_CALLBACK_TOKEN = ''
$env:DATABASE_PATH = Join-Path (Get-Location) 'instance\cooperative.db'
$env:PORT = '5001'
.\.venv\Scripts\python.exe app.py
```

Expected: server listens at **http://127.0.0.1:5001**. This opens your normal local database; it does not reset it. A fresh database starts with one administrator and no member/loan records.

Do not use `COOKIE_SECURE=true` for normal HTTP localhost login. Secure cookies are for HTTPS production. For a new terminal, repeat the local-only block when needed. Existing environment variables take priority over values in `.env`.

### D. Optional persistent local settings

You can run using the code defaults without creating `.env`. If you want a file, copy the example **only when `.env` does not already exist**:

```powershell
Copy-Item .env.example .env
```

For normal local use: `APP_ENV=development`, `COOKIE_SECURE=false`, `PORT=5001`; leave Turso and Xendit values blank. `DATABASE_PATH=` uses the normal local default. Blank `FLASK_SECRET` creates/reuses a private local `instance/session.key`. Blank `ADMIN_PASSWORD` allows first-run generated credentials. Existing database accounts are not replaced.

Edit `.env` privately in VS Code. Restart the app after configuration changes. Never replace your existing `.env` just to follow an example.

## 5. Login, accounts and logout

| Account | What it can do |
|---|---|
| Administrator | Staff accounts and full oversight |
| Bookkeeper | Register/edit members, post capital/payments and read reports |
| Loan Officer | Review applications, manage unpaid loan terms and read reports |
| Member | View own capital, applications, loan schedule and payments; submit own application; use configured test checkout |

Bookkeeper and Loan Officer now have separate permission levels. Administrator retains full oversight and the **Staff accounts** page. The school sample quota applies to all four roles; it does not mean a real cooperative needs 20 staff in each role.

**Fresh local installation:** open `instance/admin-credentials.txt` privately after first startup. First line is email; second line is password. Default fresh email is `admin@coop.local`. A generated password belongs to that local database. If `ADMIN_PASSWORD` was explicitly supplied, use the supplied bootstrap credentials instead of assuming a generated file exists.

**Existing live installation:** use the owner credentials already provided privately in **Downloads/admin-credentials.txt**. Do not assume the new local password works online. The sample live accounts are in private **Downloads/CoopLedger_Sample_Accounts.txt**.

To log in: open `/login` → enter email/password → **Sign in to workspace**. There is no public self-registration; Bookkeeper or Administrator creates each member login. New member initial passwords must be 10–128 characters. Changing `ADMIN_PASSWORD` in `.env` or Vercel does not reset an existing stored password. There is currently no self-service password-reset screen.

To log out: click **Sign out** below the profile in the sidebar. On a phone, open the navigation menu first. Closing a tab is not the same as logging out. Use a separate Chrome profile/incognito window if you want admin and member sessions open together.

## 6. Complete local practice: actual inputs and expected results

Use fictional practice data and the local-only mode from section 4. Do this on a practice database, not on the live financial ledger. Replace the example member number/email/reference if already used. For a completely separate practice file, stop the app and change only `DATABASE_PATH` to `instance\practice.db`, then start again with the same local-only block.

### Step 1 — Bookkeeper registers a member

Open **Members → Register member**.

| Field | Practice input |
|---|---|
| Member number | `LOCAL-001` |
| Full name | `Alex Santos` — fictional practice member |
| Email | `alex.local@example.test` |
| Initial password | Choose a private 10–128 character practice password |
| Phone | `09123456789` — example format only |
| Address | `Practice address` or leave optional field blank |

Click **Register member**. Expected: saved member with a working member login. Phone is optional, but a supplied phone must have exactly 11 digits. A duplicate member number/email, letters, symbols, 10-digit or 12-digit phone must be rejected.

**Members → Edit** updates the profile. Delete is allowed only for a member with no share-capital, application or loan history. Preserved financial records cannot be removed just to clean a screen.

### Step 2 — Bookkeeper records share capital

In Members, open that member's **Share capital**. Choose contribution, enter `500.00`, today's date and a unique reference such as `LOCAL-CAP-001`. Submit and confirm capital is `500.00`. A withdrawal of `100.00` with a new reference leaves `400.00`.

An excessive withdrawal must fail. Share capital is member equity; it is separate from the loan balance. Adding capital does not count as a loan repayment.

### Step 3 — Member applies

Sign out as Bookkeeper. Sign in using the member email/password you just created. Open **My applications → Apply for a loan**.

| Field | Practice input |
|---|---|
| Principal | `12000` |
| Annual interest rate | `0` |
| Term | `12` months |
| Start date | Today's Asia/Manila date, or an earlier valid date |
| Purpose | `Local workflow practice` |

Click **Calculate estimate**: expected monthly payment is **PHP 1,000.00**. This preview does not create a loan. Click **Submit application**: expected status is **Pending**. A pending request is not yet an approved loan.

For the interest demo, try principal `12000`, annual rate `12`, term `12`: monthly payment is approximately **PHP 1,066.19**, with the final installment adjusted for rounding. `12` means 12% per year; `0.12` means 0.12% per year.

### Step 4 — Loan Officer reviews pending

Sign out, log in as Loan Officer, open **Loan applications** and find the pending review card. Review final annual rate, term and start date. For this exercise keep `0`, `12` and the intended start date. Click **Approve loan**.

Expected: status Approved, one linked loan account, and a 12-row amortization schedule. Approval happens only when the admin submits the review. A repeated review must not create another loan. To test rejection, submit a second application and use **Reject application** with a reason; no loan is created for the rejected request.

### Step 5 — Open the loan and understand the schedule

Go to **Loan accounts → open the approved loan**. Check member name, principal, annual rate, term, purpose, start date and installment schedule. First installment is one month after the start date. Due dates stay anchored to that day and are clamped to the last day of shorter months.

For the zero-interest example: total repayable is **PHP 12,000.00**, monthly installment **PHP 1,000.00**, initial contract balance **PHP 12,000.00**. The formula for nonzero rates is `A = P*r / (1 - (1+r)^(-n))`, with monthly `r = annual_percent/1200`. At zero interest, use `P/n`. Python Decimal and half-up cent rounding reduce money-rounding errors.

**Running contract balance = total scheduled repayments − posted payments.** This includes scheduled interest on interest-bearing loans. It is not an early-settlement quotation. This version does not implement penalties, fees, interest rebates or loan restructuring.

### Step 6 — Bookkeeper posts a manual payment

Sign in as Bookkeeper. In the loan detail, enter amount `1000.00`, today's valid payment date and a unique reference such as `LOCAL-PAY-001`. Click **Post ledger payment**.

Expected: one payment in the ledger, paid total **PHP 1,000.00**, remaining contract balance **PHP 11,000.00**. Member can see the same updated payment and own balance after logging in again. A posted payment is preserved; there is no ordinary edit/delete payment action.

Try a duplicate reference, a negative amount, an amount above the remaining balance, a future payment date or a date before the loan starts: the app must reject it without adding a payment. If a Xendit checkout is pending, verify its provider status first; manual posting is blocked while that checkout is active.

### Step 7 — Delinquent report and CSV

As admin, open **Reports & ledger**, choose an as-of date and inspect the delinquent list. Unpaid installments strictly before that date are overdue; an installment due today is not yet overdue for today's cutoff. A historical report excludes payments dated after its cutoff.

For a visible overdue example, create another practice loan with a start date at least two months ago and leave a due installment unpaid. Use today's report date. Confirm arrears, days past due and aging bucket, then click **Export delinquent CSV**. Open the downloaded `coop-delinquent-loans.csv` in Excel or a text editor. A newly started loan may correctly produce no delinquent row.

### Step 8 — Holiday and project tools

On the loan page, click **Check holidays**. Read the response source: live provider, cache or calculated fallback. A next-working-day suggestion helps collections; it does not rewrite contractual due dates, interest or balance. The app calls `https://nagerholidays.com/api/v4/Holidays/PH/{year}` and has a Python holiday-calendar fallback.

Open **Project tools → Data pipeline** as admin and run the sample CSV. The six stages are **Acquire → Validate → Clean → Process → Store → Serve**. Expected final valid records: **20**, with duplicate removal and explicit rejection reasons for invalid rows. The pipeline stores analytical results; it does not approve operational loans or replace the member ledger.

Open **System architecture** and **Before & after** to inspect the required diagrams and UI/feature comparison. End the session with **Sign out**.

## 7. How to prepare the required presentation records locally

The original course PDF requires **at least 20 users for EACH role and at least 20 records in EACH main table**. This app now has `admin`, `bookkeeper`, `loan_officer` and `member` roles, so local presentation data needs at least 20 of each: **80 accounts**. The existing hosted owner makes the intended hosted count **81 accounts**. This is a classroom sample-data requirement.

With the app stopped and local-only environment from section 4 still set:

```powershell
.\.venv\Scripts\python.exe -m scripts.seed --samples
.\.venv\Scripts\python.exe -m scripts.preflight --presentation
$env:DATABASE_PATH = Join-Path (Get-Location) 'instance\presentation.db'
.\.venv\Scripts\python.exe app.py
```

Expected: `Overall presentation data: PASS`. The script prepares a separate fictional dataset and does not replace `cooperative.db`. Generated sample passwords are private in `instance/presentation-credentials.txt`: first line is sample Administrator/Loan Officer password, second is Member password, third is Bookkeeper password. Example local sample logins are `admin@coop.demo`, `bookkeeper1@coop.demo`, `loan_officer1@coop.demo`, and `member1@coop.demo`. Use the generated password for this local dataset, not the separate live sample password file.

The count check covers users by role, members, share entries, applications, loans, payments, payment requests, pipeline records and runs. Simulated checkout rows are presentation fixtures, not proof of a real Xendit sandbox transaction. Do not run `--hosted-samples` during routine setup/testing.

To return to normal local data, stop with Ctrl+C and run:

```powershell
$env:DATABASE_PATH = Join-Path (Get-Location) 'instance\cooperative.db'
.\.venv\Scripts\python.exe app.py
```

## 8. How to test locally

### A. Test commands in order

Stop the interactive server first. Use the local-only settings in section 4 so no cloud database is selected. Use a separate practice database if you want to keep the normal local ledger unchanged. Tests use isolated fixtures; preflight inspects the configured database, and the pipeline deliberately stores a run.

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pip list
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m scripts.preflight
.\.venv\Scripts\python.exe -m scripts.smoke_server
.\.venv\Scripts\python.exe -m scripts.vercel_build
.\.venv\Scripts\python.exe -m pipeline.run
```

| Check | Expected result / meaning |
|---|---|
| pip check / pip list | No broken dependencies; display installed modules for presentation |
| unittest | `Ran 90 tests` and `OK` at this checked revision |
| pytest | `90 passed` plus subtest results; same suite via another runner, not 180 distinct tests |
| preflight | Dependency pins, required files, database integrity, foreign keys, admin, ledger and route checks PASS |
| smoke_server | Starts a temporary real Waitress process; health/login 200 and secure-cookie check PASS |
| vercel_build | Prepares generated `public/static` from maintained application assets |
| pipeline.run | Stages finish; 20 valid records; output saved in `data/processed/last-run.json` |

An ordinary preflight PASS does not prove the 20+ sample requirement. Use `--presentation` for the separate presentation database. `--deployment` checks configured production requirements, but it does not prove a completed provider payment. Do not point a normal local smoke/test session at the production Turso database.

### B. Real browser workflow test

Install the dev requirements first. The current script expects Google Chrome at `%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe`; it does not automatically choose an arbitrary browser installation. Then run:

```powershell
.\.venv\Scripts\python.exe -m scripts.browser_check
```

It starts an isolated browser workspace and checks manual login, member registration/phone validation, capital, applications, review, schedules, payments, reports, responsive pages, diagrams and protected deletion. It also regenerates screenshots in `loan_app/static/evidence/` and `docs/browser-results.json`; review these changes before committing. A missing Chrome executable is a setup issue, not evidence that the loan computations failed.

To retain the latest unittest text evidence for presentation:

```powershell
.\.venv\Scripts\python.exe -m scripts.verify
```

This writes `docs/test-results.txt`. To show the preserved first-pass comparison, use `python -m scripts.compare_tests` through the same virtual-environment executable; the baseline is intentionally incomplete, and the script explains its expected failures.

### C. Manual acceptance checklist

| Scenario | Expected |
|---|---|
| Correct login / incorrect login | Correct user opens workspace; wrong password rejected |
| Sign out, then visit private page | Login required again |
| Anonymous `/api/loans` | HTTP 401 |
| Member tries another member's records | Forbidden; private records not exposed |
| Valid 11-digit phone / 10 or 12 digits | Valid accepted; invalid rejected |
| Duplicate member email/number | Rejected without duplicate account |
| Capital contribution and valid withdrawal | Accurate running capital balance |
| Withdrawal beyond dated balance | Rejected |
| Estimate and submit application | Estimate alone saves no loan; submit creates Pending |
| Approve / reject / repeat review | One loan / no loan with reason / no duplicate loan |
| Zero-interest and nonzero-interest schedule | Correct installment amounts and final rounding |
| Valid payment / duplicate reference / overpayment | Balance decreases once / invalid submissions rejected |
| Edit/delete with financial history | Protected as appropriate; payment history preserved |
| Overdue versus future installment | Only eligible unpaid installments counted in arrears |
| Historical report and CSV | Uses cutoff date; valid downloadable report |
| Refresh/restart | Saved data remains in the selected database |
| Phone/tablet/laptop layout | Navigation works; no page-wide horizontal overflow |
| Holiday API unavailable | Honest cache/fallback label; no false claim of a live response |
| Xendit active/completed/expired checkout | No credit until verified success; no duplicate posting; expired checkout can be released |

## 9. How to show the REST API

Start the app and log in normally in Chrome. In the same browser, open these URLs:

```text
http://127.0.0.1:5001/health
http://127.0.0.1:5001/api/dashboard
http://127.0.0.1:5001/api/members
http://127.0.0.1:5001/api/loans
http://127.0.0.1:5001/api/loan-applications
http://127.0.0.1:5001/api/reports/delinquent
http://127.0.0.1:5001/api/holidays/2026
```

`/health` is public and returns `{"status":"ok"}` if the database is reachable. Admin-only endpoints require an admin login. For details, replace the ID using an actual loan ID: `/api/loans/1` and `/api/loans/1/payments`. ID 1 is an example, not a guaranteed existing record in every database.

To show a harmless POST preview, open Chrome DevTools → Console while logged in and run the following local calculation request. It does not create a loan or payment:

```javascript
fetch('/api/schedule', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
    'X-CSRF-Token': document.querySelector('meta[name="csrf-token"]').content
  },
  body: JSON.stringify({
    principal: 12000,
    annual_rate: 0,
    months: 12,
    start_date: '2026-12-09'
  })
}).then(response => response.json()).then(console.log);
```

Use today's valid date when repeating later. The schedule API calls its term field `months`; stored loan/application records use `term_months`. Do not paste unfamiliar console code; this example only sends a schedule preview to your own running app. Changing records through POST/PUT/DELETE requires the login cookie and CSRF token. In Postman, use a separate practice environment and preserve both; the URL alone does not bypass authentication. The complete endpoint table is in README section 8.

## 10. Database inspection, backup and files to preserve

The app automatically creates its schema; you do not create tables manually in phpMyAdmin. Python's `sqlite3` is already included. Optional: **DB Browser for SQLite** from https://sqlitebrowser.org/ can open a backed-up local `.db` file for inspection. Prefer read-only inspection; financial changes should go through the app's validation.

Main tables: `users` (login/role), `members` (profile), `share_entries` (capital), `loan_applications` (review), `loans` (approved terms), `payments` (posted collection), `payment_requests` (checkout tracking), and pipeline records/runs. `app_migrations` tracks one-time changes. Passwords are stored as hashes in the database; generated credential text files are private handoff copies.

**Local backup:** stop the server, then copy the full `instance/` folder to your own private backup location. It includes the DB and local session/credential files. For example, from the project root:

```powershell
$backupTarget = Join-Path $env:USERPROFILE ('Downloads\CoopLedger-Private-Backup-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
Copy-Item -LiteralPath '.\instance' -Destination $backupTarget -Recurse
```

That backup contains private data/password files. Keep it private. To restore, stop the app, preserve the current instance folder first, then restore the intended backup and use its matching credentials. A local file backup is separate from a Turso export; use Turso's export/backup tools for hosted data before data maintenance. Do not assume a GitHub ZIP backs up the live database.

| Keep out of public Git/ZIP | Why |
|---|---|
| `.env`, `instance/`, `*credentials*.txt` | Secrets and private runtime data |
| `.venv/`, caches | Generated installed packages and temporary files |
| `.vercel/` | Local Vercel project linkage |
| Generated `public/` | Rebuilt from maintained static files |

Keep the authored source folders, tests, requirements, seed scripts, `data/raw/`, diagrams/evidence, documentation, `.env.example`, `.python-version`, GitHub workflow and deployment configuration. The preserved `ai-slop/` folder and comparisons are course evidence. Do not delete required artifacts simply because they add files.

## 11. Before deployment: what must be ready?

### Existing project — do not start over

The existing live system already has a GitHub repository, Vercel project and Turso database:

| Service | Existing destination |
|---|---|
| GitHub | https://github.com/leejitromero/elec4-cs21-cooperative-loan |
| Vercel project | `leejit-romero-s-projects/elec4-cs21-cooperative-loan` |
| Website | https://elec4-cs21-cooperative-loan.vercel.app |
| Turso database | `elec4-cs21-cooperative-loan`, group `coop-ledger` |

Use the existing owner accounts. Review production settings privately in the dashboards. Routine code updates do not need a new database, new owner account or reseeding. The updated deployment handoff records verified four-role sample data online; this guide's fresh verification checked public routes, not a new authenticated recount of the production dataset.

### Checklist for a new deployment or reviewed update

- Working source at the repository root, including `app.py`, requirements, templates, static files and `vercel.json`.
- Local automated checks and a complete manual admin/member flow pass.
- Correct GitHub repository and deploy branch. Each teammate uses their own GitHub account and makes genuine commits; another member reviews the pull request.
- Persistent Turso database with the correct engine, schema and bootstrap administrator provisioned before first Vercel startup.
- Private environment values from section 12 entered in the correct Vercel project and environment.
- Canonical HTTPS URL, stable session secret, HTTPS cookie setting, database URL/token and matching bootstrap admin details.
- Test-only Xendit credentials and webhook for the required actual sandbox payment demonstration.
- Required 20+ presentation data, external API proof, architecture, comparison and test evidence ready for the defense.

The role release is committed on `fix/separate-cooperative-roles`. The live feature release is verified; the feature branch still needs genuine teammate review before merging into `main`. Confirm the reviewed commit and GitHub Actions results before deployment; the current configuration automatically deploys Git pushes only from `main`.

## 12. First-time cloud setup and exact inputs

### A. GitHub: source code

Sign in at https://github.com as the repository owner. For this project, open the existing dedicated ELEC4 repository. If restoring to a new repository, upload the project contents so `app.py` is at its root. Invite real teammates in repository Settings → Collaborators. Use feature branches, genuine commits, pull requests and another member's review. Check the Actions tab for the Python verification workflow.

Before staging, inspect `git status` and `.gitignore`. Stage intended source/doc changes only. Never add `.env`, passwords, database files or the private recovery copy. A name in the README is credit, but does not replace an authentic contribution in Git history.

### B. Turso: persistent hosted database

For this pinned application driver, use a **Turso-engine (`tursodb`) database**, not an arbitrary legacy libSQL database. The existing database is already provisioned. For a new setup, use your own Turso account, enable Turso DB if the account requires it, and create a database through the dashboard or current official CLI. The existing project's documented CLI form is `turso db create YOUR-DATABASE-NAME --tursodb`; check your CLI help/provider docs if the UI/options change.

Copy its exact database endpoint and a database-scoped auth token privately. Use the endpoint supplied for that database; do not invent one by copying a placeholder. The application uses the pinned `turso-serverless` package for this remote mode; local development still uses Python `sqlite3`.

**Provision only a new database:** in a separate local terminal/configuration, privately fill `.env` with the new Turso URL/token and chosen `ADMIN_EMAIL`/`ADMIN_PASSWORD` (10–128 characters), while using `APP_ENV=development`, `COOKIE_SECURE=false` and leaving `VERCEL` unset. Clear the local-only shell overrides first or use a fresh terminal; environment overrides would otherwise keep remote values blank. Verify which database you selected, then run:

```powershell
.\.venv\Scripts\python.exe -m scripts.seed
.\.venv\Scripts\python.exe -m scripts.preflight
```

Expected: new remote schema, one administrator and no operational records. Verify that administrator's login against the intended remote database. This is an intentional remote write step, separate from ordinary local tests. Do not provision/reseed the existing production database as a troubleshooting shortcut.

When returning to local SQLite, use the local-only block in section 4. Changing bootstrap environment credentials later does not rotate stored hashes; account recovery/rotation requires an intentional stored-account update and matching private records.

### C. Vercel: import or maintain the Flask project

In https://vercel.com/dashboard, open the existing project. For a genuinely new setup: **Add New → Project → Import Git Repository** and choose the dedicated ELEC4 repository.

| Setting | Input |
|---|---|
| Framework | Flask, retaining the included project configuration |
| Root Directory | Repository root, `./` — `app.py` is already there |
| Production branch | `main`, after intended changes are reviewed and merged |
| Build command | `python -m scripts.vercel_build` from `vercel.json` |
| Python | `3.14` from `.python-version` |
| Entry point | Exported Flask `app` in `app.py` |
| Runtime dependency source | `requirements.txt` |
| Static assets | Generated `public/static/`, built from existing application assets |

Do not enter `elec4-cs21` as the root directory for this dedicated repository. Do not set `python serve.py` as a Vercel start command or put the SQLite file in the deployment bundle. The existing function configuration uses Singapore and a 60-second maximum duration. Vercel's official Flask documentation supports an exported Flask app at `app.py` and static files in `public/`.

### D. Production Environment Variables — what to enter

Open the selected Vercel project's **Settings → Environment Variables**. Enter values under **Production**. Use the existing values for this existing project; the labels below are instructions, not literal secret values to paste.

| Variable | Exact type of value to enter |
|---|---|
| `APP_ENV` | `production` |
| `COOKIE_SECURE` | `true` |
| `FLASK_SECRET` | One persistent random secret of at least 32 characters |
| `LIVE_URL` | `https://elec4-cs21-cooperative-loan.vercel.app` for the existing project |
| `TURSO_DATABASE_URL` | Exact provisioned database endpoint from Turso |
| `TURSO_AUTH_TOKEN` | Private token for that database |
| `ADMIN_EMAIL` | Exact administrator email used for initial provisioning |
| `ADMIN_PASSWORD` | Corresponding private bootstrap password; remote validation requires 10–128 characters |
| `XENDIT_SECRET_KEY` | Test secret key beginning `xnd_development_`, when the sandbox is configured |
| `XENDIT_CALLBACK_TOKEN` | Matching private Test-mode webhook verification token |

Generate a session secret privately, only for a **new** installation:

```powershell
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
```

Copy it privately into the destination field. Do not include it in screenshots, reports or chat. Keep the same `FLASK_SECRET` across routine redeploys so existing sessions remain valid. Vercel supplies `VERCEL=1`; leave `DATABASE_PATH` unset there. `PORT` is for the local server and does not need to be set for this Vercel Flask deployment. Keep debug disabled.

Save settings and deploy/redeploy the reviewed code. Environment-variable changes apply to a new deployment, so **redeploy after a change**. For a new project, set `LIVE_URL` to the final canonical HTTPS address once known and redeploy if it changes. Preview environments need their own isolated database/configuration before being enabled; do not casually reuse production credentials for test deployments.

Official setup references: [Flask on Vercel](https://vercel.com/docs/frameworks/backend/flask), [Vercel environment variables](https://vercel.com/docs/environment-variables), [Turso Python documentation](https://docs.turso.tech/sdk/python/quickstart), [Turso database creation](https://docs.turso.tech/cli/db/create). Provider dashboards and free-plan limits may change; check your own account's Usage/Billing before enabling paid features.

## 13. Deploying an update and checking it online

1. Finish the local changes and tests. Inspect the diff, especially account/environment files.
2. Commit intended source changes on a feature branch and open a pull request. Another actual teammate reviews it, then merge the reviewed commit into `main`.
3. GitHub Actions should pass. Check Vercel **Deployments** for the correct commit and Production destination. If a necessary private environment value changed, save it and redeploy.
4. Open the deployment and inspect build/runtime logs if it fails. Confirm `/health` returns `{"status":"ok"}` and the login page and CSS load.
5. Log in as the intended admin, verify that existing records persist, then check a member login and permissions. Sign out between roles.
6. Test a full workflow in a separate staging database/deployment when financial writes are needed. Do not create/delete arbitrary production payments just to test a redeploy.
7. For the actual presentation dataset, verify the required counts in the selected hosted database and retain evidence. Local `--presentation` PASS alone does not prove hosted counts.
8. Check holiday lookup source, configured test checkout, responsive layout and CSV download. Keep the private evidence files separate from public credentials.

Normal redeploys must preserve the Turso database. A code rollback restores an earlier deployment; it does not automatically undo database writes. For changes to schema/data, take a hosted backup/export first and follow an intentional migration plan.

## 14. Xendit TEST payment: setup and real proof

**Current gap:** the integration code and mocked failure/success tests pass, but the existing handoff does not contain an actual completed Xendit sandbox transaction proof. Finish this before claiming the payment requirement is fully demonstrated. A seeded `SIMULATED` row is not a provider transaction.

1. Sign in to your own Xendit dashboard. Switch to **Test/Sandbox mode** and complete any account/product setup required by that account.
2. Create/get a **test secret key** and test webhook verification token. Keep them private. The app intentionally accepts the `xnd_development_` key prefix for checkout.
3. In Vercel Production variables for this project, set `XENDIT_SECRET_KEY`, `XENDIT_CALLBACK_TOKEN` and the correct `LIVE_URL`; redeploy. All payment actions must remain TEST MODE.
4. Configure the provider's relevant Payment Session callbacks to this HTTPS endpoint:

```text
https://elec4-cs21-cooperative-loan.vercel.app/xendit/webhook
```

5. Confirm the dashboard's callback token matches the server value. A localhost URL is not publicly reachable by Xendit; use a separate test deployment/database for development provider callbacks.
6. On an eligible test loan with a remaining installment, click **Start test checkout**. The server chooses the amount from the ledger, creates/resumes a provider session and opens Xendit's hosted page.
7. Complete only with the provider's currently documented sandbox instruments. Do not use real card numbers, personal e-wallet funds or live-mode keys. Capture the clearly labeled test checkout and provider result.
8. The server checks the callback token and independently fetches the matching session status. Only a verified **COMPLETED** session posts one `xendit_test` ledger payment. A redirect/success URL alone never credits the loan.
9. Confirm the provider reference, one new ledger payment and the correct reduced balance. Refresh or repeat notification: no duplicate payment. Show cancellation/expiry separately: no false payment.
10. If a checkout remains pending, use **Verify pending checkout**. ACTIVE remains pending; confirmed completed posts once; confirmed expired/canceled releases the manual-payment block. If status lookup fails, refresh/check again before retrying payment.

Retain proof of the app's test button, hosted provider page, completed test result, ledger reference/balance and rejected/canceled or duplicate behavior. Redact secrets. Optional authenticated evidence: `/api/loans/ID/payment-requests` and `/api/loans/ID/payments`.

Official references: [Create a Payment Session](https://docs.xendit.co/apidocs/create-session) and [Webhook handling](https://docs.xendit.co/docs/handling-webhooks). The provider's documentation describes server-created sessions and asynchronous webhook outcomes. Core manual loan payments work without Xendit configured, but the course's CS-21 sandbox demonstration remains a separate requirement.

### First-time Xendit account setup (Taglish)

**Status checked 9 December 2026:** may Xendit Test account na ang owner. Configured na ang private test key/token sa Vercel at verified ang actual API checkout creation/status lookup (ACTIVE, uncompleted). Webhook URL saving and actual sandbox payment outcome proof remain to be completed. Existing manual payments continue to work.

1. Open [Xendit Dashboard](https://dashboard.xendit.co), choose **Sign up / Create account**, and use your own email. Complete email verification and answer account details truthfully. Account owner ang gagawa ng signup and any required terms/verification. If onboarding asks for business details you do not have, ask Xendit about an academic sandbox; do not invent a business or submit someone else's ID.
2. Once dashboard access is available, select **Test mode**. Availability can depend on region/account and payment method. Do not switch to Live or deposit money for this school test.
3. Go to **Settings → Developers → API Keys**, create a **test secret key** with only the needed payment read/write permissions. The app requires the `xnd_development_` prefix. Use the secret key, not the public key.
4. Go to **Settings → Webhooks** and copy the private verification token. Configure **Payment Session – Completed** and **Payment Session – Expired** callbacks to the HTTPS endpoint above. Select the Payment Session product, not an unrelated Payment Link or payment-request webhook.
5. Open [the Coop Ledger Vercel project](https://vercel.com/leejit-romero-s-projects/elec4-cs21-cooperative-loan), then **Settings → Environment Variables**. Add `XENDIT_SECRET_KEY` and `XENDIT_CALLBACK_TOKEN` for **Production**, mark sensitive where supported, and retain the existing `LIVE_URL`. Keep all Turso, owner and Flask values unchanged. Never paste secret values in chat, screenshots, GitHub or a submission ZIP.
6. Redeploy the intended reviewed source. Since main does not yet contain the roles update, do not redeploy an old main snapshot accidentally. Either finish PR #2 review/merge first or deploy the exact verified feature commit with the existing CLI process.
7. The provider's **Test & Save** sample notification checks delivery only. With the correct callback token, the dashboard's unregistered sample is acknowledged with HTTP 200 and `ignored: true`; no payment or checkout record is created. The receiver accepts both the dashboard's legacy `data.id` and the current API's `data.payment_session_id`, rejecting conflicting identifiers. Registered checkouts still require an independent provider status/detail verification before any credit. A delivery success is not payment proof.
8. When setup is ready, say **“Xendit Test account ready; keys saved privately.”** No key values are needed in chat. We can then verify the actual provider connection and capture the outcomes below.

Official setup: [pre-integration checklist](https://docs.xendit.co/docs/payments-integration-setup). Provider-hosted checkout and asynchronous results: [Payment Sessions](https://docs.xendit.co/apidocs/create-session). Test instruments must come from the current official instructions for the enabled channel.

### Required sandbox evidence checklist

Use fictional presentation records and a private backup before a positive test that will add a ledger payment. Record the loan ID, starting balance, provider session/reference, test amount, time and ending balance. Screenshots must hide secrets and unrelated personal data.

| Actual scenario | Expected result and evidence | Current status |
|---|---|---|
| Successful TEST payment | Provider COMPLETED; one `xendit_test` payment; ending balance = starting balance − verified amount | Waiting for account/test keys |
| Failed TEST attempt | Provider shows declined/failed attempt; no completed-session credit, ledger unchanged | Waiting for enabled channel's official failure instrument |
| Cancelled checkout | No new payment. Closing the page alone may leave session ACTIVE; verify provider status and wait for confirmed cancellation/expiry before retry/manual posting | Waiting for actual provider session |
| Duplicate delivery / repeated verification | Same successful session still produces exactly one payment | Waiting for successful session |
| Invalid callback token | App rejects callback, no ledger credit; mocked automated coverage already exists | Automated coverage passed; actual sandbox check pending |

A failed attempt can leave its session ACTIVE for another attempt; do not invent a FAILED session state. Save the provider attempt result plus unchanged ledger. A generic dashboard sample, a seeded SIMULATED row, or a mocked test is not an actual transaction.

## 15. Troubleshooting: symptom → action

| Symptom | What to check / do |
|---|---|
| `py`/`python` not recognized | Install Python, reopen terminal, check the executable/version |
| Windows opens Microsoft Store instead of Python | Use installed `py -3.14` or the actual Python executable |
| Virtual environment broke after moving folder | Rebuild `.venv` from requirements; preserve `instance/` |
| Activation script blocked | Use `.\.venv\Scripts\python.exe` directly; activation is optional |
| Module not found | Install requirements using that same virtual-environment executable |
| Port 5001 already in use | Stop the old app, or set `$env:PORT='5002'` and use port 5002 |
| Browser cannot reach localhost | App terminal must still be running; check the printed host/port |
| Login repeatedly returns to login on localhost | Use development + `COOKIE_SECURE=false`; restart and clear stale local cookies |
| Password from Downloads fails locally | Online and fresh local databases may have different credentials; use the matching file |
| Form session expired | Refresh page and retry once; preserve CSRF cookie/token for API requests |
| No members/loans after fresh startup | Expected for a clean database; register them or select prepared presentation DB |
| Local record missing online | Separate databases; use the same live URL for shared online work |
| Unexpected remote records locally | Stop, inspect environment selection, blank Turso settings for local-only mode |
| Phone rejected | Exactly 11 digits when supplied; no spaces, `+63`, letters or punctuation |
| Payment is blocked by pending checkout | Verify provider status first; do not bypass or manually rewrite the ledger |
| Xendit button absent | Both valid test key and callback token must be configured, then redeploy |
| Holiday output says calculated/cache | Read the source label; fallback/cache is not a fresh external API call |
| Preflight says a dependency pin differs | Install the included requirements with the intended Python environment |
| Browser script cannot find Chrome | Install Chrome in its expected path or intentionally update that test's executable path |
| Vercel 500/startup failure | Check runtime logs, production secret/cookie settings, Turso credentials, engine and provisioned schema |
| Vercel CSS missing | Check the included build command generated `public/static` and redeploy |
| No automatic deploy after pushing | Check reviewed `main` commit and Git integration; other branches are disabled by this config |
| Changed env value has no effect | Check target project/environment, remove stale shell overrides, restart or redeploy |
| Remote database request failed | Check provider status/token; refresh ledger before resubmitting an uncertain financial write |

## 16. What was actually checked for this guide?

**9 December 2026.** Verification ran in a temporary source copy with an isolated SQLite database and all Turso/Xendit credentials disabled. The existing operational databases were not used for those test writes. Browser automation used installed Chrome and the available Playwright package from this computer's other local Python environment; a fresh computer should install `requirements-dev.txt` as shown above.

| Verification | Result |
|---|---|
| unittest | PASS — 90 tests |
| pytest | PASS — 90 tests, 77 subtests |
| Installed dependency consistency | PASS — no broken requirements |
| CSV pipeline | PASS — 20 valid records, rejected-row reasons retained |
| Clean workspace preflight | PASS |
| Separate presentation seed/count preflight | PASS — required role/table minimums |
| Actual local Waitress smoke | PASS — health/login, secure cookie and manual login checks |
| Vercel asset build | PASS |
| Browser workflow/responsive checks | PASS — 19 grouped browser checks; no JavaScript errors or server-error responses |
| Existing local database, read-only | Integrity `ok`; 1 user and 0 members, loans and payments |
| Public live `/health`, `/login`, `/static/style.css` | HTTP 200 |
| Anonymous live `/api/loans` | HTTP 401, as expected |
| Exact schedule API example in section 9 | HTTP 200; PHP 1,000 monthly and 12 schedule rows |
| Fresh holiday service lookup | LIVE provider response; 18 PH holiday rows for 2026 |
| Public GitHub contribution / PR check | Contributors: `leejitromero`, `KentWinsley`, `Crstphrsnn`; role upgrade is in PR #2, awaiting genuine teammate review |

These checks cover local behavior and public hosted reachability. They do not establish a new authenticated live financial audit, a new cloud backup, a completed payment at Xendit, or genuine teammate contribution history. Current role evidence is in `docs/hosted-role-results.json`, `docs/role-preservation-results.json` and `docs/role-release-results.json`; earlier hosted-workflow evidence is retained in `docs/deployment-results.json`.

### Fresh GitHub clone rehearsal completed

On 9 December 2026, a new temporary folder was cloned from GitHub's `fix/separate-cooperative-roles` branch, with a brand-new Python 3.14 virtual environment and pinned dependencies installed from scratch. All 90 unittest tests and 90 pytest tests (77 subtests) passed. Dependency consistency, asset build, baseline comparison, CSV pipeline, clean preflight, 80-account presentation preparation/counts and the real Waitress localhost smoke check passed. All database writes were confined to the temporary clone; Turso and Xendit variables were explicitly blank.

Actual commands, exit codes, durations and tested source revision: [clean-clone-results.json](docs/clean-clone-results.json). This verifies the automated local setup from GitHub. The group still needs to practice the oral demonstration and complete the actual sandbox payment.

### Items that still need actual account/user action for submission

- Complete a real Xendit **sandbox** transaction and capture provider-to-ledger proof.
- The live role/table minimums passed; recheck before presentation if data is intentionally changed.
- All three accounts now appear as contributors. Kent and Cristopher have README commits; document actual feature/test ownership accurately. Have a teammate review PR #2 from their own account, then merge when checks pass. Contributor presence alone does not establish the full individual-work requirement.
- Confirm the intended reviewed source is merged/deployed and the instructor can open the live URL.
- Rehearse the complete flow, external API source, tests, pipeline, architecture and before/after comparison. Every member should be able to explain the whole system.

## 17. Short explanations for the presentation

**“Anong database ninyo?”** Local SQLite for local development; persistent Turso database for Vercel. Same app selects the database by configuration. Local records do not auto-sync online.

**“Bakit hindi SQLite file lang sa Vercel?”** Temporary function files are not a durable shared ledger. Persistent remote storage keeps records available across requests and redeploys.

**“Sino ang nag-a-approve?”** Loan Officer (or Administrator oversight). Member submits Pending; Loan Officer reviews and explicitly approves or rejects. Approval creates one loan and its schedule.

**“Paano kinukuha ang balance?”** Total scheduled contract repayments minus posted payments. Share capital is separate equity. The balance includes scheduled interest and is not an early-settlement amount.

**“Paano ninyo tini-test?”** 90 automated tests, real browser workflow checks, preflight, isolated sample-data checks, pipeline and local WSGI smoke. Actual external payment proof requires a real sandbox transaction in addition to mocked tests.

**“Ano ang external API?”** Philippine holiday lookup through Nager.Holidays. The app labels live, cached and calculated sources and suggests a working collection date without changing contractual terms.

**“Paano ninyo pinipigilan ang fake payment?”** Test-only provider checkout, callback-token validation, independent provider status check, matching request details and unique payment reference. Browser redirects alone cannot post a payment.

**“Anong syllabus topics ang nasa code?”** Arithmetic and loops in `loan_app/calculations.py`; functions across routes/domain; classes in services and pipeline stages; exceptions in validation/error handling; file I/O in CSV, cache and export processing. The detailed topic/function map and complete endpoint table are in README.

For daily use, follow section 6. For local setup, sections 3–5. For testing, sections 7–9. For deployment, sections 11–14. Use `PRESENTATION_GUIDE.md` for the separate defense rehearsal.

## 18. Role upgrade: revised local practice

The role-separated source is ready locally and deployed online. All four live role types were verified in real HTTP and browser checks. Normal local owner login is unchanged. Administrator opens **Staff accounts** to create Bookkeeper and Loan Officer logins (name, unique email, role and a private 10–128-character initial password). Then follow section 6 with these logins:

1. Bookkeeper: register member and post capital.
2. Member: sign in, calculate estimate and submit Pending.
3. Loan Officer: sign in, review requested terms, approve or reject.
4. Bookkeeper: sign in, open approved loan and post received payment.
5. Member: verify own updated balance/payment; staff can read reports.
6. Administrator: manages staff accounts and can oversee all operations. Sign out between users.

For local sample practice, run section 7 and use the four local sample emails listed there. The password file now has three private lines; old first/second passwords are preserved. Bookkeeper cannot approve; Loan Officer cannot post payments or change member profiles; Member cannot view another member's records. Both staff roles may read member/loan/report data for their responsibilities.

Verified hosted sample emails are `admin01@coop.example`, `bookkeeper01@coop.example`, `officer01@coop.example` (Loan Officer) and `member01@coop.example`. Verified live role counts: **21 Administrator, 20 Bookkeeper, 20 Loan Officer, 20 Member**. Existing `officer01`–`officer20` accounts keep their IDs/passwords while their role becomes Loan Officer. Owner stays `jitlee@coop.local` with the same password.

See DEPLOYMENT.md's four-role maintenance section for the backup, explicit migration command, integrity checks and release order. The owner approved the private backup and production schema change. Both rehearsals, the live role upgrade, preservation checks and hosted login/permission checks passed. Real Xendit sandbox payment proof remains outstanding.

### Completed live release evidence

The four-role upgrade is live and verified on 9 December 2026. Production counts: 21 Administrator, 20 Bookkeeper, 20 Loan Officer and 20 Member. All 80 sample logins plus the owner passed. Actual Chrome checks passed every role at 390/768/1280px with no JavaScript or server errors. Existing owner credentials and original financial rows were preserved; authenticated reviews/payments made during maintenance remain saved. The private online account file is `Downloads/CoopLedger_Sample_Accounts.txt`. Real Xendit sandbox transaction proof and genuine peer review/contributor history remain separate tasks.

## 19. Final submission and team review

### Genuine review of PR #2

1. Kent or Cristopher signs in to their **own** GitHub account and opens [PR #2](https://github.com/leejitromero/elec4-cs21-cooperative-loan/pull/2).
2. Read the description and **Files changed**. Confirm role permissions in `loan_app/auth.py`, approval/payment route checks, preservation migration and tests. Read the AI disclosure and correct contributor names.
3. Clone the PR branch using the commands below; run the tests and try the assigned flow. Report what was actually checked. A suggested review statement is: “Reviewed [files]; ran [commands/results]; tried [workflow]; findings: [actual findings].” Replace every bracket with real observations.
4. Use **Review changes → Approve** only when satisfied; otherwise request the specific fix. A PR author cannot supply the required independent review for their own PR. Do not share logins or manufacture reviews.
5. The owner checks both Python CI jobs, resolves review findings and merges PR #2. Confirm Vercel deploys the merged main revision and `/health` is healthy. Do not force push main or reset the production database.
6. PR #1 predates the integrated roles work. Compare it with the merged main before closing it as superseded; do not merge an obsolete branch blindly.

### Fresh clone commands for teammates

Choose a new local folder once. The feature branch is needed until PR #2 is merged; afterward normal main is sufficient. These commands create a private local SQLite database, never connect to the hosted ledger, and do not copy anyone's credentials.

```powershell
git clone --branch fix/separate-cooperative-roles https://github.com/leejitromero/elec4-cs21-cooperative-loan.git CoopLedger-Practice
cd CoopLedger-Practice
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt pytest==9.2.0
$env:APP_ENV='development'
$env:COOKIE_SECURE='false'
$env:VERCEL=''
$env:TURSO_DATABASE_URL=''
$env:TURSO_AUTH_TOKEN=''
$env:XENDIT_SECRET_KEY=''
$env:XENDIT_CALLBACK_TOKEN=''
$env:DATABASE_PATH=''
$env:ADMIN_EMAIL='admin@coop.local'
$env:PORT='5001'
$env:FLASK_DEBUG='0'
$env:ADMIN_PASSWORD=''
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m scripts.preflight
.\.venv\Scripts\python.exe -m scripts.seed --samples
.\.venv\Scripts\python.exe -m scripts.preflight --presentation
$env:DATABASE_PATH=(Join-Path (Get-Location) 'instance\presentation.db')
.\.venv\Scripts\python.exe app.py
```

Open `http://127.0.0.1:5001`. Local sample logins: `admin@coop.demo`, `bookkeeper1@coop.demo`, `loan_officer1@coop.demo`, `member1@coop.demo`. Passwords are in local `instance/presentation-credentials.txt`: line 1 Admin/Loan Officer, line 2 Member, line 3 Bookkeeper. These are distinct from online sample passwords. Stop with **Ctrl+C**. Follow section 9 for the full pipeline/comparison/WSGI checks and optional browser setup.

### Ten-minute live defense practice

| Time | Presenter / action | What to explain |
|---|---|---|
| 0–1 minute | Jit: problem, intended users, role overview | Human review prevents automatic loan approval; bookkeeper handles money posting |
| 1–3 minutes | Kent: Bookkeeper registers fictional member, capital; Member submits application | Phone validation; capital is separate; Pending has no approved loan |
| 3–5 minutes | Cristopher: Loan Officer reviews and approves | Configurable rate/term; human decision; schedule generated after approval |
| 5–6 minutes | Kent: Bookkeeper posts PHP 1,000 against PHP 12,000 / 0% / 12 months | PHP 1,000 installment; balance becomes PHP 11,000; no duplicate reference |
| 6–7 minutes | Cristopher: Member own ledger; staff delinquency report/CSV | Member cannot access another account; report uses its as-of date |
| 7–9 minutes | Jit: pipeline logs, holiday source, architecture, AI before/after, tests | Explain actual Python functions/classes, errors/file I/O and honest source labels |
| 9–10 minutes | All: sandbox outcome and questions; sign out | Show actual provider proof when available; each member explains their actual work |

These are proposed presentation speaking assignments, not claims of who authored code. Practice in local presentation data first; do not repeatedly add financial records online merely to rehearse. Save screenshots/results actually obtained. Each member must answer the role/security, balance, database, API and AI-assistance questions in `PRESENTATION_GUIDE.md`.

Before submission: fill the instructor's class-sheet/repository link, obtain the genuine peer review, finish real sandbox outcomes, and rehearse together. Automated checks cannot certify that the three presenters understand the system.


### Xendit dashboard compatibility update - 9 December 2026

The Xendit test secret and webhook token are now configured as private Vercel Production Secrets. The user keeps the private local input file in Downloads/CoopLedger_Xendit_Test.env; Xendit values are blank in the project .env in OneDrive. No secret is committed or packaged. The dashboard delivery test uses a legacy session identifier field, so the receiver accepts both identifier forms and acknowledges unregistered authenticated samples without creating ledger entries. Actual provider payment completion proof remains pending. The Test and save button verifies delivery only; follow it with real app-created sandbox success, failed-attempt and cancellation tests.

Latest callback regression: **94 unittest tests and 94 pytest tests, including 77 subtests, passed**. An actual Xendit API probe created one uncompleted PHP 1,000 TEST checkout and independently confirmed ACTIVE; no production financial record was written. This validates connectivity, not a successful payment. See docs/xendit-webhook-results.json.

Repeated checkout fix: Xendit inline customer objects create new customers rather than upserting the member reference. Each new checkout now uses its unique server-generated reference for that inline test customer. An ACTIVE checkout is still reused. A regression test enforces provider duplicate-customer behavior and verifies a fresh checkout after expiry for the same member. No member personal data is sent.
