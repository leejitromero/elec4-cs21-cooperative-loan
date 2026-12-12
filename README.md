# 1. Coop Ledger · ELEC4 CS-21

**Live role update verified • 9 December 2026:** Administrator, Bookkeeper, Loan Officer and Member now have separate server-enforced permissions. Online counts: **21 Admin (owner + 20 samples), 20 Bookkeeper, 20 Loan Officer and 20 Member**. Owner credentials and existing financial history are preserved. Local verification: 90 tests and 19 browser checks; all 80 sample logins plus the owner were verified online.

For step-by-step commands, sample inputs, database choices and deployment settings, see the [complete Taglish local setup, testing and deployment guide](LOCAL_SETUP_AND_DEPLOYMENT.md).

[![Python verification](https://github.com/leejitromero/elec4-cs21-cooperative-loan/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/leejitromero/elec4-cs21-cooperative-loan/actions)

**Cooperatives Loan Amortization and Member Ledger** — a Python application for member records, share capital, reviewed loan applications, amortization, payments and delinquent reporting.

**Live system: [elec4-cs21-cooperative-loan.vercel.app](https://elec4-cs21-cooperative-loan.vercel.app)** — deployed on 6 December 2026. Local preview: <http://127.0.0.1:5001>. Project repository: [leejitromero/elec4-cs21-cooperative-loan](https://github.com/leejitromero/elec4-cs21-cooperative-loan). Repository owner: [leejitromero](https://github.com/leejitromero).

Fresh local startup creates one Administrator and no operational records. The live system has 81 accounts: the preserved owner plus 20 sample Administrators, 20 Bookkeepers, 20 Loan Officers and 20 Members. Login and application review remain manual, and samples are never reloaded on restart. Actual Xendit sandbox proof and genuine member review/contributions remain separate submission tasks. See DEPLOYMENT.md and section 17.

New user? Start with the [complete user guide](USER_GUIDE.md) for login accounts, password location, sign out, and every officer/member workflow.

For online use, open the live URL and **USER_GUIDE.md**. **START.bat** runs the separate local copy. Use **PRESENTATION_GUIDE.md** to rehearse, **DEPLOYMENT.md** for hosting maintenance, and this README for technical details.

| Folder | Why it stays |
|---|---|
| `loan_app/` | Working application: calculations, database, routes, services, pages and design assets |
| `pipeline/` | Six separate processing stages; required by the course guide |
| `tests/` | Automated checks required for the live presentation |
| `docs/` | Required architecture/pipeline diagrams and retained verification evidence |
| `ai-slop/` | Preserved first-pass comparison required by the course guide |
| `data/raw/` | Sample CSV for the processing demonstration |
| `scripts/` | Commands for seed data, verification, browser evidence and packaging |
| `.github/` | Automated checks after the project is uploaded to GitHub |

`.venv/` contains installed packages, not thousands of files authored for this project. `instance/` contains your local records and generated credentials. Both stay out of the submission ZIP and Git. Do not delete `instance/`. Duplicate documents and optional old captures have been removed; sandbox setup is consolidated in DEPLOYMENT.md.

## 2. Problem, objectives and users

Small cooperatives compute loan amortization and member balances by hand, which leads to errors and disputes. This CS-21 application connects member records, share capital, requested loan terms, schedules, payments and overdue reporting.

| CS-21 requirement | Implemented behavior |
|---|---|
| Intended users | Separate Bookkeeper and Loan Officer workspaces, restricted member access, and Administrator oversight |
| Member records and share capital | Member directory plus dated contributions/withdrawals, references and running equity balance |
| Loan application, configurable interest and term | Members submit requests; officers approve/reject with reviewed rates and terms; approval creates one loan |
| Amortization schedule generation | Fixed monthly reducing-balance schedule with Decimal rounding and zero-interest support |
| Payment posting and running balance | Immutable loan payments, reconciled contract balance and installment allocation |
| Delinquent loans report | As-of-date arrears, overdue installments, oldest unpaid due date, days past due, aging buckets and CSV |
| Suggested stack | Python, Flask, local SQLite, pytest; Vercel configuration with persistent SQLite-compatible Turso storage |
| Syllabus topics | Arithmetic operators, loops, functions, classes/objects, exceptions and file I/O, mapped in section 7 |

Share capital is member equity, not a loan repayment or an automatic debt offset. Four authorization roles are implemented: `admin`, `bookkeeper`, `loan_officer`, and `member`. Bookkeepers register/edit members, record capital and post payments. Loan officers review applications and manage unpaid loan terms. Staff read the cooperative portfolio/reports; only members are restricted to their own records. Administrators manage staff accounts and retain full oversight.

The application provides consistent calculations across overview, loan details and reports; validates data before persistence; protects each member's records; and makes the processing pipeline inspectable. Officers administer the cooperative. Members view their own accounts and can open a configured test checkout.

The model is fixed-payment, monthly, reducing balance: `A = P*r/(1-(1+r)**(-n))`, where `r = annual_percent/1200`. At zero interest, `A = P/n`. Monetary values use Decimal with half-up cent rounding. The final installment adjusts to clear principal. Due dates stay anchored to the stored loan start date, clamped to each month's last day.

**Contract balance = sum of the scheduled installments − recorded payments.** This includes scheduled interest and is not an early-settlement quote. The collection projection allocates recorded credits to the oldest scheduled installment first, interest before principal; fully paid installments are excluded. Delinquency counts unpaid installments strictly before the report date, allocates dated payments oldest first, and excludes later payments from historical reports. No grace period or penalties are added. Loan and payment business dates follow Asia/Manila on every host. Rates support up to four decimal places, and active loan starts cannot be future-dated. No fees, penalties, re-amortization after partial payments, interest rebates, or credit decisions are modeled.

## 3. Features and screenshots

- Manual role-based sign-in, database roles and hashed passwords; one administrator on a fresh local start. Hosted presentation records are explicitly loaded once. Bookkeepers and loan officers have separate server-enforced write permissions; Administrator has staff-account management.
- Member registration with immediate login access, editing, search and protected deletion.
- Share-capital contributions and withdrawals with dated running balances and overdraw protection.
- Member loan applications with officer approval/rejection and preserved decision history.
- Delinquent-loan aging and historical as-of reporting, with a dedicated CSV export.
- Loan create/read/update/delete workflow, with terms locked once payment/checkout history exists.
- Python API repayment preview, full amortization schedule, payment ledger and settlement status.
- Finite-number, cent-precision, date, ownership and duplicate-reference validation.
- Consistent reports, spreadsheet-safe CSV export and print layout.
- Six-stage CSV pipeline, saved per-stage logs, rejected-row reasons and CLI execution.
- Cached PH public holiday lookup and optional next-working-day collection suggestions.
- Xendit Payment Sessions **test integration** with database-derived amounts, callback-token verification, server-to-server status checks and duplicate-callback protection.
- Shared design system with a deep green sidebar, readable financial totals, numbered workflow, clear empty states, and status colors.
- Actual first-pass/final screenshots, shared comparison tests, architecture page with light/dark mode and responsive layouts.

![Overview, desktop](loan_app/static/evidence/after-desktop.png)

| Loan workflow | Pipeline |
|---|---|
| ![Repayment preview](loan_app/static/evidence/feature-after.png) | ![Pipeline run](loan_app/static/evidence/pipeline-desktop.png) |

Phone evidence: [overview](loan_app/static/evidence/after-mobile.png), [dark architecture](loan_app/static/evidence/architecture-dark-mobile.png). Additional evidence: [login](loan_app/static/evidence/login-desktop.png), [ledger](loan_app/static/evidence/loan-detail-desktop.png).

## 4. Tech stack and installed modules

Python 3.11+; validated here with Python 3.14. Flask/Jinja templates, SQLite, standard-library unittest, Requests, python-dotenv and Waitress. The frontend uses local CSS, inline SVG icons and small vanilla JavaScript interactions. Backend logic, CSV processing and tests are Python. There is no Node.js server, processing job or test runner.

The runtime requirements are pinned to the tested installations:

| Package | Version | Package | Version |
|---|---|---|---|
| Flask | 3.1.3 | Werkzeug | 3.1.9 |
| Jinja2 | 3.1.6 | MarkupSafe | 3.0.4 |
| blinker | 1.9.0 | click | 8.5.1 |
| itsdangerous | 2.2.0 | requests | 2.34.2 |
| urllib3 | 2.8.0 | certifi | 2026.11.20 |
| charset-normalizer | 3.5.3 | idna | 3.21 |
| python-dotenv | 1.2.4 | waitress | 3.0.2 |
| holidays | 0.110 | python-dateutil | 4.0.0 |
| tzdata | 2026.6 | turso-serverless | 0.1.0 |

The table above lists every pinned runtime module in [requirements.txt](requirements.txt). Run `python -m pip list` in your active project environment to show the current installed inventory during presentation. Pip itself is the virtual environment's installer. Optional Python browser tooling is separated into [requirements-dev.txt](requirements-dev.txt); it is not needed to run the application or unittest.

Live hosting: Vercel Flask function, with persistent Turso-engine storage in Singapore. Local development uses standard SQLite. The included Waitress entry point remains available for a local production-server smoke check. Actual cloud connectivity and core operations passed verification; see section 14.

The requested pytest runner is supported: `python -m pytest -q`. Verified development versions are pytest 9.2.0, colorama 0.4.6 (Windows), iniconfig 2.3.1, packaging 26.4, pluggy 1.7.0 and Pygments 2.21.0. Optional Playwright/greenlet browser tooling is declared in requirements-dev.txt; it is not a runtime requirement.

## 5. System architecture

Open [/architecture](http://127.0.0.1:5001/architecture) or the standalone [docs/architecture.html](docs/architecture.html). It includes the status legend, layered components, connection labels, deployment path, processing path, two runtime journeys, phone layout and dark-mode switch. Hosting and credentialed payments are labeled by their actual status.

```mermaid
flowchart TD
  U[Officers and members] --> F[Jinja pages and local browser UI]
  F -->|session and CSRF protected JSON| A[Flask web and REST routes]
  A --> D[Loan and Ledger domain]
  A --> P[CSV pipeline stages]
  D --> S[(Local SQLite / hosted Turso)]
  A --> C[Share capital and loan applications]
  C --> S
  A --> R[As-of delinquency and aging report]
  R --> S
  P --> S
  A --> H[Nager.Holidays service and cache]
  A --> X[Xendit TEST Payment Sessions]
  X -->|token verified webhook and independent status lookup| A
```

## 6. Processing pipeline

```mermaid
flowchart LR
  A[Acquire: CSV file or sample] --> B[Validate: types and ranges]
  B -->|valid rows| C[Clean: trim and deduplicate IDs]
  B -->|invalid rows| X[Rejected-row error log]
  C --> D[Process: Loan amortization]
  D --> E[(SQLite pipeline_records)]
  E --> F[Serve: REST summary and saved run]
  F --> G[Pipeline page and charts]
  H[Nager.Holidays v4] --> I[24-hour cache]
  I --> J[Loan collection-date suggestions]
  H -->|unavailable| K[Calculated PH calendar]
  K --> J
```

Acquire reads a bounded CSV; Validate separates invalid rows; Clean trims and removes duplicate source IDs with a set; Process uses the Loan class; Store upserts analytical records; Serve returns counts and recursive totals. The independent holiday path enriches live loan schedules. See [detailed stage inputs/outputs and CLI commands](docs/pipeline.md). Run `python -m pipeline.run` for current terminal output. The `/pipeline` page displays the persisted last run, records in/out, status, timing and errors.

## 7. Course topics map

| Required topic | Working file / function |
|---|---|
| Variables, data types, comments, input, arithmetic `+ - * / **` | `loan_app/calculations.py:monthly_payment`, `amortization_schedule`; REST/form inputs |
| Integer division `//` and modulo `%` | `calculations.py:add_months` calculates the year/month; `scripts/seed.py:seed_samples` creates varied fixtures |
| Strings and string methods | `domain.py:text_field`, `member_fields`; `pipeline/acquire.py:AcquireStage.run`; `clean.py:CleanStage.run` |
| `if`, `if/else`, `if/elif` selection | `calculations.py` domain rules; `app.py:domain_error`; role/ledger decisions in `api.py` |
| `for`, `while`, `break`, `continue` | Schedule loop; `AcquireStage.run` CSV loop and EOF break; `HolidayService.annotate_schedule` next-working-day loop; `ValidateStage.run` rejection continue |
| Lists, tuples, dictionaries | Schedule rows; `scripts/seed.py:MEMBER_NAMES/OFFICER_NAMES/PURPOSES`; JSON payloads and pipeline results |
| Functions, modules and sets | Domain helpers and six stage modules; `CleanStage.run` duplicate-ID set; holiday year set |
| Exceptions, custom exceptions and `try/except/else/finally` | `ValidationError`, `ConflictError`, `PipelineError`, `HolidayServiceError`, `PaymentServiceError`; `db.py:connect` transaction lifecycle |
| File input/output | CSV acquire, CLI JSON output, generated ignored local admin credentials, holiday disk cache, CSV export and saved test reports |
| Recursion | `pipeline/base.py:recursive_total`; balanced split with empty/single-item base cases, used by ServeStage |
| Classes, objects, constructors, instance variables and methods | `Loan`, `Ledger`, service objects and each PipelineStage subclass |
| Protected/private state | `Ledger._schedule` and `Ledger.__total`; `PaymentService.__key`; stage `_notes` |
| Inheritance and polymorphism | Abstract `PipelineStage`; Acquire/Validate/Clean/Process/Store/Serve override `run`; `execute_pipeline` invokes their shared interface |
| Git and GitHub | Dedicated project repository linked above; members must contribute their own real work using their own accounts, branches and reviewed PRs |

## 8. RESTful API

Permission source of truth: `loan_app/auth.py::PERMISSIONS`. `GET /api/staff` lists staff names/emails/roles; `POST /api/staff` creates an initial-password staff account. Both require Administrator. Passwords/hashes are never returned. New role samples are explicit and idempotent: local `python -m scripts.seed --samples` supplies 20 accounts in all four roles (80 total); the existing hosted upgrade targets 21 administrators including the owner, 20 bookkeepers, 20 loan officers and 20 members (81 total). Owner credentials, existing IDs and financial records are preserved.


JSON errors consistently use `{"error":"Readable message"}`. Collections use `{"data":[...]}`. Session authentication is established through `/login`. Every JSON POST/PUT/DELETE requires `X-CSRF-Token`, obtained from the current page's `csrf-token` meta element. The webhook is exempt from session CSRF because it authenticates the provider token instead.

Representative bodies:

```json
{"member_no":"M-0001","name":"Member Name","email":"member@example.com","phone":"","address":"","password":"choose-a-member-password"}
```

```json
{"member_id":1,"principal":12000,"annual_rate":0,"term_months":12,"purpose":"Education","start_date":"2026-12-05"}
```

| Method | Path | Purpose / request body | Sample response | Required role |
|---|---|---|---|---|
| GET | `/api/dashboard` | Visible-portfolio metrics and actual scheduled projections; none | `200 {"loans":20,"projections":[...]}` | Signed in; member-scoped |
| GET | `/api/members` | Member directory; none | `200 {"data":[{"id":1,...}]}` | Staff |
| POST | `/api/members` | Register profile and login; member body above | `201 {"id":21,...}` | Admin / Bookkeeper |
| GET | `/api/members/<id>` | One member; none | `200 {"id":1,...}` | Staff |
| PUT | `/api/members/<id>` | Replace profile; member body without password | `200 {"id":21,...}` | Admin / Bookkeeper |
| DELETE | `/api/members/<id>` | Delete a member without capital/application/loan history; none | `204`, or `409` with history | Admin / Bookkeeper |
| GET | `/api/loans` | Loan resources; none | `200 {"data":[...]}` | Staff / owning member |
| POST | `/api/loans` | Create loan; loan body above | `201 {"id":21,"balance":12000,...}` | Admin / Loan Officer |
| GET | `/api/loans/<id>` | Terms, schedule and payments; none | `200 {"id":1,"schedule":[...],...}` | Staff / owning member |
| PUT | `/api/loans/<id>` | Replace terms before payment/checkout; loan body | `200 {...}` or `409` | Admin / Loan Officer |
| DELETE | `/api/loans/<id>` | Delete without history; none | `204` or `409` | Admin / Loan Officer |
| GET | `/api/loans/<id>/payments` | Payment ledger; none | `200 {"data":[...]}` | Staff / owning member |
| POST | `/api/loans/<id>/payments` | Manual entry; `{"amount":100,"paid_on":"2026-12-05","notes":"Received payment"}` | `201 {"id":21,"amount":100,...}` | Admin / Bookkeeper |
| POST | `/api/schedule` | Preview; `{"principal":10000,"annual_rate":12,"months":12,"start_date":"2026-12-05"}` | `200 {"monthly_payment":888.49,"schedule":[...],...}` | Public session + CSRF |
| GET / POST | `/api/members/<id>/shares` | Read capital ledger / post `{entry_type,amount,posted_on,notes,submission_id}` | `200` ledger / `201`, `409` if overdrawn | Admin/Bookkeeper post; staff or owning member read |
| GET / POST | `/api/loan-applications` | Own/all requests / loan body above | `200 {data:[...]}` / `201 {id,status:pending}` | Staff/owning member read; member or Admin submit |
| GET | `/api/loan-applications/<id>` | One request and decision | `200 {...}` | Staff / owning member |
| POST | `/api/loan-applications/<id>/review` | `{decision,decision_note,annual_rate,term_months,start_date}`; approval terms optional | `200 {status,loan_id}`; duplicate review `409` | Admin / Loan Officer |
| GET | `/api/reports/delinquent?as_of=YYYY-MM-DD` | Arrears/aging at historical cutoff; none | `200 {as_of,data,summary}` | Staff |
| GET | `/api/holidays/<year>` | Cached PH public holidays; none | `200 {"data":[...],"cache_ttl_hours":24}` | Signed in |
| GET | `/api/loans/<id>/calendar` | Suggested collection dates; none | `200 {"data":[{"suggested_date":"...",...}]}` | Staff / owning member |
| GET | `/api/pipeline-runs` | Last saved run; none | `200 {"data":{"stages":[...],...}}` | Staff |
| POST | `/api/pipeline-runs` | Run sample `{}` or uploaded `{"csv":"source_id,..."}` | `201 {"id":21,"summary":{...},...}` | Staff |
| GET | `/api/pipeline-records` | Stored analytical output; none | `200 {"data":[...]}` | Staff |
| POST | `/api/loans/<id>/checkout` | Create/reuse test checkout; `{}`; browser amount ignored | `201 {"checkout_url":"https://...","amount":...}` or reused `200` | Admin / Bookkeeper / owning member |
| POST | `/api/loans/<id>/checkout/refresh` | Independently verify pending status; `{}` | `200 {"status":"COMPLETED",...}` or ACTIVE/EXPIRED/CANCELED/no pending | Admin / Bookkeeper / owning member |
| GET | `/api/loans/<id>/payment-requests` | Test session history; none | `200 {"data":[...]}` | Staff / owning member |
| POST | `/xendit/webhook` | Provider envelope `{"event":"payment_session.completed","data":{"payment_session_id":"ps-..."}}` | `200 {"ok":true,"status":"COMPLETED"}` | Verified provider token |

Status codes: 200 read/update, 201 created, 204 deleted, 400 malformed/invalid/CSRF, 401 missing login or bad webhook token, 403 wrong role/owner, 404 unknown resource, 409 duplicate or protected history, 503 external provider unavailable, 500 unexpected server failure. HTML pages use friendly error pages. Database queries use bound values.

The table and request bodies above are the API reference. Automated endpoint tests are in `tests/test_api.py` and `tests/test_services.py`. The app's forms, charts, calendar and pipeline invoke these endpoints directly.

## 9. External APIs and sandbox payments

| Service | Purpose | Key |
|---|---|---|
| [Nager.Holidays v4](https://nagerholidays.com/api) | PH holidays; collection-date suggestions without changing the loan contract | No key for the public endpoint used |
| [Xendit Payment Sessions](https://docs.xendit.co/apidocs/create-session) | Hosted PHP **test** checkout and verified session settlement | Test secret key and test callback token |

The holiday API uses `GET https://nagerholidays.com/api/v4/Holidays/PH/<year>`, five-second timeouts, response validation and a 24-hour disk cache. Provider failure activates a clearly labeled cached/calculated fallback; the contractual schedule remains unchanged. See the provider's [usage information](https://nagerholidays.com/api) before hosting; caching avoids unnecessary repeated requests.

The application returns HTTP 200 with usable collection-date suggestions even during a provider outage: [current application proof](docs/holiday-application-proof.json). It first uses a fresh live cache, then a provider cache up to 30 days old, then the pinned [python-holidays PH calendar](https://holidays.readthedocs.io/en/main/api/). Source metadata and visible warnings distinguish calculated/stale data from live data. Calculated data is cached for five minutes. Future and special proclaimed holidays need confirmation; the original contract is never changed. A failed remote request is not retried for every remaining year within the same schedule lookup. Run `python -m scripts.live_holidays` to record the current mode; calculated fallback does not claim successful live connectivity.

Xendit implementation follows its [current hosted-session documentation](https://docs.xendit.co/apidocs/create-session), [session status endpoint](https://docs.xendit.co/apidocs/get-session) and [webhook authentication guide](https://docs.xendit.co/v1/docs/handling-webhooks). Requests time out after ten seconds. Production-key prefixes are rejected. The next unpaid installment amount is computed server-side. Active sessions are reused, and manual entries are blocked while checkout is pending. A callback token is checked with constant-time comparison; the backend then queries the provider and checks session ID, merchant reference, amount, PHP currency and PH country. Only verified COMPLETED sessions post a unique ledger entry. The Verify pending checkout action uses the same provider verification to reconcile a delayed callback, preventing an expired session from blocking manual entries indefinitely. Expired/canceled/unconfirmed sessions do not post payments. A successful browser redirect is never trusted as payment proof.

**Actual Xendit sandbox execution is pending test credentials and provider webhook configuration.** The public webhook route is deployed, but no provider account is configured. Mocked success/failure/cancel/duplicate tests are evidence of code behavior, not proof of a real provider checkout. Required real screenshots and setup are listed in the [payment proof checklist](DEPLOYMENT.md#7-xendit-sandbox-setup-and-proof). SIMULATED seed requests are clearly labeled fixtures.

## 10. Installation and local run

Open a terminal in this project directory:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip list
python -m scripts.seed
python -m unittest discover -s tests -v
python app.py
```

On macOS/Linux replace activation with `source .venv/bin/activate`. Windows with execution-policy restrictions can use `.venv\Scripts\python.exe` directly without activation. On this machine, `START.bat` handles environment setup, runs tests and starts the app. Open <http://127.0.0.1:5001>. Manually enter the admin email/password from ignored `instance/admin-credentials.txt` (email on the first line, password on the second), then Sign in to workspace. There are no role-fill buttons or displayed passwords. Bookkeeper or Administrator registers member logins with an initial password. Sign out is explicitly labeled in the navigation. Read [USER_GUIDE.md](USER_GUIDE.md) for the complete flow.

Alternatively use `flask --app app run --port 5001` for development, or `python serve.py` for Waitress. Static `python -m http.server` cannot run this application's Python backend, database or API.

## 11. Environment variables

Copy `.env.example` to `.env` and keep the latter out of Git.

| Variable | Meaning / default |
|---|---|
| `FLASK_SECRET` | Stable random session secret; persisted in ignored instance/session.key when absent locally; mandatory with 32+ characters in production |
| `APP_ENV` | `development` locally; `production` on the HTTPS host; validates required hosting settings |
| `DATABASE_PATH` | SQLite file; blank defaults to `instance/cooperative.db` |
| `PORT` | HTTP port, default 5001 |
| `TURSO_DATABASE_URL` / `TURSO_AUTH_TOKEN` | Persistent hosted storage; leave blank for local SQLite |
| `ADMIN_EMAIL` / `ADMIN_PASSWORD` | Initial administrator; local email defaults to admin@coop.local and a generated password file; hosted storage requires explicit stable credentials, password 10–128 characters |
| `VERCEL` | Supplied by Vercel; selects temporary cache path and disables startup initialization |
| `COOKIE_SECURE` | `false` for local HTTP; `true` for hosted HTTPS |
| `LIVE_URL` | Actual deployed address for project configuration; do not invent one |
| `XENDIT_SECRET_KEY` | Blank until configured; test `xnd_development_...` key only |
| `XENDIT_CALLBACK_TOKEN` | Blank until configured; server-only test webhook token |

Generate a session secret with `python -c "import secrets; print(secrets.token_hex(32))"`. Never paste provider secrets into source, screenshots, commits or chat messages.

## 12. Database setup and sample data

Normal startup initializes the schema and **one admin only** when no administrator exists. It never adds sample members, loans, payments or pipeline runs. `python -m scripts.seed` performs the same normal bootstrap and prints counts; repeated runs do not duplicate the admin. Existing records are preserved on restart. On Vercel, provision schema/admin locally once before deploying; cold starts do not initialize storage.

Local credentials: ignored `instance/admin-credentials.txt`, email first line and password second line. Fresh extracted installations generate their own password. If `ADMIN_PASSWORD` is explicitly set, those configured credentials are used for initial creation instead. Changing environment variables or the credential text file does not reset an already stored password hash.

**Daily flow:** admin registers member/password → member submits Pending application → admin reviews and approves → linked loan and computed schedule → admin posts received payment → balances/reports update. Capital entries are separate member equity. Application approval is manual. The normal navigation groups advanced presentation tools under collapsed Project tools.

```mermaid
erDiagram
  MEMBERS ||--o| USERS : authenticates
  MEMBERS ||--o{ SHARE_ENTRIES : owns
  MEMBERS ||--o{ LOAN_APPLICATIONS : submits
  MEMBERS ||--o{ LOANS : owns
  LOAN_APPLICATIONS |o--o| LOANS : approved_as
  LOANS ||--o{ PAYMENTS : records
  LOANS ||--o{ PAYMENT_REQUESTS : initiates
  PIPELINE_RECORDS {
    string source_id PK
    float monthly_payment
    float total_repayable
  }
  PIPELINE_RUNS {
    int id PK
    string source
    string result_json
  }
```

Staff users have no member link. Members have at most one login. Foreign keys, unique references and immediate write transactions protect history and balance checks. Operational money is computed with Decimal and normalized to cents; this bounded academic app persists numeric values as SQLite REAL. Production financial storage should use integer minor units or fixed-scale decimals.

**Separate local presentation dataset.** The PDF requires 20 users per actual authorization role and 20+ main records; the current hosted samples below meet that quota. A fresh one-admin workspace does **not** meet it. This optional command prepares a separate local database for rehearsal:

```powershell
python -m scripts.seed --samples
python -m scripts.preflight --presentation
```

| Role / table | Clean start | Separate presentation dataset |
|---|---:|---:|
| Administrator users | 1 | 20 |
| Bookkeeper users | 0 | 20 |
| Loan Officer users | 0 | 20 |
| Member users | 0 | 20 |
| users | 1 | 80 |
| members, share_entries, loan_applications, loans, payments | 0 each | 20 each |
| payment_requests | 0 | 20 SIMULATED rows; never provider proof |
| pipeline_records, pipeline_runs | 0 each | 20 each, from actual fixture processing |

**Hosted verification, 9 December 2026:** 21 Administrators including the owner, 20 Bookkeepers, 20 Loan Officers and 20 Members; at least 20 records in every main table. Current verified row counts are recorded in docs/role-release-results.json; user activity may increase them. Every original account ID/password hash and financial record was retained. Authenticated application review that occurred during maintenance was preserved, not overwritten from the old backup. SIMULATED checkout rows remain fixtures, not actual Xendit provider proof.

Hosted sample emails: `officer01@coop.example` through `officer20@coop.example`, and `member01@coop.example` through `member20@coop.example`. Current presentation passwords are in private `Downloads/CoopLedger_Sample_Accounts.txt` and ignored `instance/hosted-sample-credentials.txt`; never commit them. The existing owner account is now personalized as Jit Lee S. Romero, separate from the 20 fictional officers. Current login details are in private `Downloads/admin-credentials.txt`. Sample members/officers use realistic fictional full names; display names and requested passwords were updated without changing ledger history. Simple presentation passwords are not built-in source defaults.

For a deliberately configured remote database, `python -m scripts.seed --hosted-samples` adds this dataset once without replacing existing users/history. Load the intended remote settings securely first; this option refuses a local-only database. It has collision rollback and a resumable pipeline checkpoint. Normal startup and the default seed command do not add samples. Each of the 20 pipeline fixture runs processes actual input; logs are not copied. Current sample counts are recorded in [deployment evidence](docs/deployment-results.json).

Presentation files: `instance/presentation.db` and `instance/presentation-credentials.txt`. The first credential line is the sample-admin password, second is sample-member password. Sample emails are `admin@coop.demo`, `admin2@coop.demo` through `admin20@coop.demo`, and `member1@coop.demo` through `member20@coop.demo`. All names/contacts are fictional; passwords stay outside source and ZIP. Normal startup never selects this database automatically.

To deliberately run that separate dataset, stop the server first, then use PowerShell:

```powershell
$env:DATABASE_PATH = (Resolve-Path 'instance/presentation.db').Path
python app.py
# After stopping that server, return to the normal database:
$env:DATABASE_PATH = $null
python app.py
```

Keep remote database variables blank for local presentation mode. The commands above preserve `instance/cooperative.db`. Tests and browser automation use temporary isolated databases, not the user's operational records. Earlier workspace records were backed up under ignored `instance/backups/` before the clean reset. No presentation database is loaded by the delivered normal workspace.

## 13. Testing and evidence

```powershell
python -m unittest discover -s tests -v
python -m scripts.verify
python -m scripts.compare_tests
python -m scripts.preflight
python -m scripts.smoke_server
python -m pytest -q
```

The updated runtime passed **105 unittest tests**, including additive hosted-data preservation, collision rollback and interruption recovery. Coverage also includes every stage's positive/negative/boundary behavior, inherited and overridden methods, monetary invariants, month-end dates, custom exceptions, role/ownership restrictions, CRUD, new-user login, duplicate references, settlement, pipeline logs, holiday failures, checkout amounts and verified/idempotent callbacks. External calls in unit tests are mocked; no unittest requires internet access. CI also runs pytest on Python 3.11 and 3.14.

The [first actual GitHub Actions run](https://github.com/leejitromero/elec4-cs21-cooperative-loan/actions/runs/47624645704) passed on Python 3.11 and 3.14: unittest, pytest, asset build, comparison tests, pipeline, clean/presentation preflight and the Waitress smoke check. This is CI proof; it is not deployment or a provider transaction.

Actual output: [test-results.txt](docs/test-results.txt), [test screenshot](loan_app/static/evidence/tests.png), [browser-results.json](docs/browser-results.json). Browser evidence exercises role-separated grouped checks with no JavaScript exceptions or server 5xx responses, at desktop 1440×1000 and phone 390×844, with additional overflow checks at 768, 1024 and 1280 pixels. Table content scrolls within its container; page layout remains within each viewport. Browser automation is functional verification, not a formal accessibility certification.

Optional screenshot regeneration uses Python Playwright and an installed Chrome browser:

```powershell
pip install -r requirements-dev.txt
python -m scripts.browser_check
```

The browser checker starts with one admin and zero preloaded records, exercises manual login and the complete member/application/approval/payment flow, then removes its temporary database. Inspect the screenshots yourself before presentation.

Fresh GitHub clone verification also passed in a new temporary Python environment: 90 unittest and 90 pytest tests, dependency check, build, comparison, pipeline, both preflights and actual Waitress localhost smoke. See [clean-clone-results.json](docs/clean-clone-results.json) for the tested revision and scope.

The Xendit webhook accepts the current `data.payment_session_id` and the dashboard's legacy `data.id`, rejecting conflicting IDs. Authenticated unregistered delivery probes return `ignored: true` without creating a checkout/payment. Known sessions still require independent provider verification and remain idempotent. Dashboard delivery success is not a completed sandbox payment. See [webhook regression evidence](docs/xendit-webhook-results.json).

## 14. Deployment

**Deployed:** [public HTTPS system](https://elec4-cs21-cooperative-loan.vercel.app), Python 3.14, Flask and Turso in Singapore. The [health endpoint](https://elec4-cs21-cooperative-loan.vercel.app/health) checks the actual database. Hosted presentation records were explicitly added after initial clean setup. The owner account was personalized and its password updated at the user's request; passwords remain outside Git and ZIP. Fresh ZIP installations generate a separate local password. Visible app branding is Coop Ledger, with the three supplied team names in the footer; course labels remain in submission documentation.

The dedicated GitHub repository is connected to Vercel. `vercel.json` selects Flask, the Singapore function region and automatic production deployment from `main`. Other branches do not automatically deploy; configure a separate preview database before enabling previews. `app.py` is the serverless entry point, and the build prepares CDN assets from `loan_app/static/`. `.vercelignore` excludes credentials, runtime databases, environments and development dependencies from CLI uploads.

Actual hosted browser checks passed original admin and sample officer/member login, logout, role isolation, populated dashboard, pending requests, delinquency/CSV and responsive layouts at 320, 390, 768 and 1440 pixels, with no JavaScript exceptions or server 5xx responses. Live evidence: [login](loan_app/static/evidence/live-login.png), [desktop](loan_app/static/evidence/live-desktop.png), [phone](loan_app/static/evidence/live-mobile.png). See [deployment evidence](docs/deployment-results.json) for the scope of hosted checks, isolated cloud integration and persistence verification.

Follow [DEPLOYMENT.md](DEPLOYMENT.md) for maintenance and rollback. Vercel uses Hobby; Turso uses free Starter with overages disabled. Hosted sample quotas are met. Xendit TEST credentials are configured privately on Vercel. Actual provider payment proof, each member's authentic contributions and peer review, the class-sheet link and final rehearsal remain pending. Manual admin-posted payments work independently. [Vercel Flask guide](https://vercel.com/docs/frameworks/backend/flask), [Python runtime](https://vercel.com/docs/functions/runtimes/python), [remote driver guidance](https://github.com/tursodatabase/turso-docs/blob/main/sdk/python/quickstart.mdx).

## 15. AI first pass versus engineered comparison

The exact short prompt and accepted baseline live in [ai-slop/PROMPT.md](ai-slop/PROMPT.md). This baseline was generated during the current improvement session. It is distinct from the user's uploaded starter. The production app never registers the baseline application or serves its source directory.

| Area | First pass | Engineered version |
|---|---|---|
| Code structure | Standalone HTML and one simple formula | Domain, route, database, service and pipeline modules |
| Readability | Dense inline layout/logic | Named operations, consistent components and labeled inputs |
| Validation | Missing domain rules; ignores interest | Shared finite-input, range, date and ledger rules |
| Error handling | Raw arithmetic exceptions | Friendly consistent errors and explicit failure states |
| Security | Local demo without account control | Hashed passwords, role checks, CSRF and verified callbacks |
| Accessibility | Sparse labels and focus support | Labels, focus cues, skip link and live regions |
| Responsiveness | Fixed desktop width | Responsive phone layout and contained table scrolling |
| Performance | Static placeholder metrics | Database-backed metrics and cached holiday results |
| Tests | Same 8 tests: 3 pass, 4 fail, 1 error | Same 8 tests pass; full 94-test suite passes |
| Documentation | No operational guide | 17-section README and saved evidence |

Desktop: [before](loan_app/static/evidence/before-desktop.png) / [after](loan_app/static/evidence/after-desktop.png). Phone: [before](loan_app/static/evidence/before-mobile.png) / [after](loan_app/static/evidence/after-mobile.png). Feature: [before](loan_app/static/evidence/feature-before.png) / [after](loan_app/static/evidence/feature-after.png). View the side-by-side [/compare](http://127.0.0.1:5001/compare) page.

Shared contract results: [before](docs/comparison-before-tests.txt), [after](docs/comparison-after-tests.txt). The same `tests/test_contract.py` runs against both implementations using `python -m scripts.compare_tests`. Its eight checks cover zero interest, the interest formula, negative principal, zero/fractional months, nonfinite input, closing principal and principal-split reconciliation. They do not replace the complete application test suite. Never expose the baseline server publicly.

## 16. AI usage disclosure

OpenAI Codex helped inspect the supplied ZIP and requirements PDF, identify gaps, implement improvements, create a separate first-pass comparison artifact, write tests/docs and capture genuine local browser evidence. The `codex-dev-workflows:feature-development` skill and its Python guidance structured implementation and verification. The `codex-dev-workflows:pre-release-review` skill guided the GitHub publication audit, credential exclusions and readiness checks. Python pypdf extracted the supplied guide; Python Playwright exercised the local UI. Official Nager.Holidays, python-holidays, Xendit, Vercel and Turso documentation was checked. The clean-start revision separates optional fixtures from normal initialization, adds explicit manual review buttons and labeled sign out, and simplifies the guides around six core files. The CS-21 alignment adds share capital, application review, dated delinquency reporting, pytest support and Vercel storage configuration. Additional review added explicit fallback provenance, payment reconciliation, strict input checks, Philippine business dates and deployment preflight checks. No Node.js backend, data processor or test runner was used.

AI-assisted code must be reviewed, understood and explained by the group. This README does not assert that AI-generated work constitutes an individual member's own authored contribution. The group must disclose assistance as required and answer the defense independently.

## 17. Contributors

| Full name | GitHub | Contribution visible in repository history |
|---|---|---|
| Jit Lee S. Romero | [leejitromero](https://github.com/leejitromero) | Repository owner and maintainer; imported the AI-assisted application and integrated the role upgrade. AI assistance is disclosed in section 16. |
| Kentwinsley R. Maravilla | [KentWinsley](https://github.com/KentWinsley) | README contribution, [Function system testing](https://github.com/leejitromero/elec4-cs21-cooperative-loan/commit/674a913e1e44e9b998760c164b1211d3b65e9d0e). |
| Cristopher T. Domantay | [Crstphrsnn](https://github.com/Crstphrsnn) | README contribution, [System Quality Assurance](https://github.com/leejitromero/elec4-cs21-cooperative-loan/commit/2dee73933ea6ed3e1ad9ffbfad413fb475060675). |

The owner confirmed the account-to-name mapping on 9 December 2026. All three accounts appear in the public contributors list. The two teammate commits modify README; their commit titles alone do not establish implementation or test-code ownership. Each member should explain and demonstrate their own actual work, using their own account for further contributions and reviews. Preserve AI disclosure and genuine authorship.

The role upgrade and teammate documentation commits are integrated in [PR #2](https://github.com/leejitromero/elec4-cs21-cooperative-loan/pull/2). A genuine teammate review is still required before merge. Follow the review checklist and timed defense rehearsal in [the complete guide](LOCAL_SETUP_AND_DEPLOYMENT.md#19-final-submission-and-team-review).

Live role evidence: [release results](docs/role-release-results.json), [hosted login/permission checks](docs/hosted-role-results.json), [preservation audit](docs/role-preservation-results.json). The owner-approved CLI release is live; main will receive the updated roles after review and merge.


## Automatic references and loan balance activity

- New manual payments receive a server-generated `PAY-YYYYMMDD-<unique suffix>` reference; share-capital entries receive `SH-YYYYMMDD-<unique suffix>`. Reference fields are removed from both forms. Client-provided manual references are ignored. Existing references and verified Xendit provider references are preserved.
- My loan accounts and each loan detail show a dated **+ Loan / − Payment** activity table with a running contract balance. The opening loan movement includes principal plus full scheduled interest, matching the existing calculation model; it does not charge extra interest. Share capital and pending applications stay separate. Status/search filters limit the activity shown on the loan-list page.
- Browser forms include a random `submission_id` so a lost response/repeated click cannot post the same payment or capital entry twice. An exact replay returns the original result/reference; changing the amount, target account, posting type or actor with that same ID is rejected. This applies atomically with the ledger write. Independent REST clients should supply a fresh UUID submission ID for each new posting and reuse it only for a retry; omitting it creates a new posting on every request.
- `GET /api/loans/<id>` now includes `activity` (`kind`, `sign`, `amount`, `reference`, `running_balance`) for the owning member or authorized staff. The list API keeps summary rows compact. No existing loan, payment, password or reference is rewritten.
- New technical table: `posting_submissions`, storing request fingerprints and original results for safe retries. It is not a new financial ledger and is not filled with sample money. Back up the database and add this table before deploying to the hosted runtime, where initialization is intentionally disabled.

**Demo:** Bookkeeper opens an approved loan -> enters amount/date -> Post ledger payment -> generated reference and **− Payment** appear -> Member opens My loan accounts and sees the updated running balance. For example, a PHP 12,000 zero-interest loan shows **+ PHP 12,000**, a PHP 1,000 payment shows **? PHP 1,000**, and the remaining balance is **PHP 11,000**.
