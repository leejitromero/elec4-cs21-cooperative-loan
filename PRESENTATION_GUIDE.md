# Coop Ledger: Taglish System Flow at Defense Guide

**Live role update verified • 9 December 2026:** Administrator, Bookkeeper, Loan Officer and Member now have separate server-enforced permissions. Online counts: **21 Admin (owner + 20 samples), 20 Bookkeeper, 20 Loan Officer and 20 Member**. Owner credentials and existing financial history are preserved. Local verification: 90 tests and 19 browser checks; all 80 sample logins plus the owner were verified online.

**ELEC4 CS-21 — Cooperatives Loan Amortization and Member Ledger**

Readiness check: **6 December 2026**

**Team:** Jit Lee S. Romero · Kentwinsley R. Maravilla · Cristopher T. Domantay

Live: <https://elec4-cs21-cooperative-loan.vercel.app>

GitHub: <https://github.com/leejitromero/elec4-cs21-cooperative-loan>

**Paano gamitin:** unahin ang sections 1–6 para sa basic flow; sundan ang presentation sa section 11; mag-practice gamit ang section 12. Complete button instructions: [USER_GUIDE.md](USER_GUIDE.md).

Practice guide ito, hindi advance copy ng actual questions. Ayon sa course PDF, ang tinawag na member ay sasagot nang mag-isa sa actual Q&A, without AI, notes o tulong ng teammates. Intindihin at sabihin sa sariling words.

## 1. All goods na ba ang system?

**Working at deployed na ang core system. Hindi pa 100% complete ang school submission.** Magkaiba ang gumaganang application at ang kumpletong presentation requirements.

| Requirement | Current status | Kailangan pa |
|---|---|---|
| Limang CS-21 core features | Implemented at tested | Final hosted end-to-end rehearsal |
| Vercel HTTPS deployment | Verified | I-check ulit bago presentation |
| Persistent cloud database | Turso; survived redeployment | Ingatan ang settings; huwag i-reset |
| Admin/member accounts at permissions | Original admin, sample officer/member login, role isolation at logout verified online | Private sample account file ihanda para sa panel |
| Tests | 90 tests pass; Python 3.11/3.14 CI checks passed | Run unittest live sa presentation PC |
| Holiday API | Latest live check returned 18 PH holidays for 2026 | Ipakita ang actual source/fallback label |
| Pipeline, REST API, architecture, before/after | Implemented with diagrams/evidence | Show pages, endpoints at run logs |
| README | 17 required sections present | Final contributor ownership/details |
| Required live sample data | **Verified online:** 20 sample admins + original owner, 20 members; 20+ rows bawat main table | Fictional records only; preserve actual history |
| Xendit sandbox payment/proof | **Pending: implementation/mocked tests exist; actual provider not configured** | Test account/keys, webhook, actual success/failure/cancellation evidence |
| Real group contributions at peer review | **Pending completion** | Sariling work/commits ng bawat member; ibang member ang reviewer |
| Class-sheet URL, slides at rehearsal | **Group action pending** | Remarks link, confirmed slot, timed practice |

Five core features: **member records/share capital; configurable loan application; amortization schedule; payment posting/running balance; delinquent-loans report.**

Para sa CS-21, huwag basta tawaging optional ang payment-provider requirement: ang PDF case table ay may loan payments via Xendit/HitPay, at section 8 ang sandbox rules. Manual payment posting alone is not proof of online provider integration.

Status sources: actual code, [deployment evidence](docs/deployment-results.json), [latest verified CI](https://github.com/leejitromero/elec4-cs21-cooperative-loan/actions/runs/47630551868), at bagong read-only live check. Course requirements: supplied PDF pages 1–5, 10–11, 17–21 at 23–24. School checklist ang PDF; actual behavior ay kinumpirma sa code/checks.

## 2. One-minute explanation

> “Sir, ang system namin ay Coop Ledger. Para ito sa small cooperatives na mano-mano pa ang loan computation at balance tracking. Bookkeeper ang nagre-register ng members at nagre-record ng share capital. Member ang nagsu-submit ng loan application. Kapag manually approved ng Loan Officer, kino-compute ng system ang amortization schedule. Kapag may natanggap na bayad, Bookkeeper ang nagpo-post sa ledger at nag-a-update ang balance. May overdue report din. Python at Flask ang backend, SQLite locally, at persistent Turso database online sa Vercel.”

**Memory line:** Register → Apply → Review → Schedule → Payment → Balance → Report.

| Term | Simpleng meaning |
|---|---|
| Share capital | Puhunan/equity ng member; hiwalay sa utang |
| Principal | Original amount na hiniram |
| Annual interest | Percentage bawat taon; `12` means 12% yearly |
| Term | Bilang ng buwan ng repayment |
| Amortization | Pag-hati ng repayment sa scheduled installments |
| Ledger | Sunod-sunod na recorded transactions |
| Contract balance | Total scheduled repayments minus recorded payments |
| Delinquent | May unpaid installment na lampas na sa due date at cutoff |

## 3. Roles at permissions

| Gawain | Administrator | Bookkeeper | Loan Officer | Member |
|---|---|---|---|---|
| Staff logins | Create/view | No | No | No |
| Member records | Manage | Manage | Read | Own profile through own accounts |
| Share capital | Post/read | Post/read | Read | Read own |
| Submit application | On behalf of member | No | No | Own |
| Approve/reject and unpaid terms | Yes | No | Yes | No |
| Manual payments | Post/read | Post/read | Read | Read own |
| Reports and pipeline | Yes | Yes | Yes | No |


**Four authorization roles:** `admin`, `bookkeeper`, `loan_officer`, `member`. Bookkeeper handles members/capital/payments; Loan Officer handles review and loan terms; Member handles own application/records; Administrator handles staff accounts and oversight. The three intended operational users are now separate in code. The additional Administrator role is also included in the 20-per-role quota.

Bookkeeper or Administrator ang gumagawa ng member at linked login; walang public self-registration. Fresh local startup: one admin, zero preloaded operational records. Sa current live system: 21 Administrators including the owner, 20 Bookkeepers, 20 Loan Officers and 20 Members. All role logins and permissions were verified. Walang automatic login, approval o sample loading on startup.

Verified live data: at least 20 records in each main table; actual counts are in docs/role-release-results.json. Additional genuine user applications, approvals and payments are preserved. Owner credentials are separate from the 80 fictional sample logins in the private Downloads account list. All three group names remain developer credits.

## 4. Main system flow

```mermaid
flowchart TD
    A[Bookkeeper logs in] --> B[Register member and initial password]
    B --> C[Record share capital if applicable]
    C --> D[Member logs in and submits application]
    D --> E[Pending request; no loan yet]
    E --> F[Loan Officer reviews final terms]
    F -->|Reject with reason| G[Rejected; no loan created]
    F -->|Approve| H[Create one linked loan]
    H --> I[Compute amortization schedule]
    I --> J[Bookkeeper posts received payment]
    J --> K[Update ledger and balance]
    K --> L[Member view and delinquency report]
    L --> M[Sign out]
```

**Text flow:** Bookkeeper login → register member → optional capital entry → member login/apply → Pending → Loan Officer review → approved loan/schedule → Bookkeeper posts payment → balance/report → logout. Rejected requests create no loan; member can submit a new request. Share capital stays separate.

### Step 1 — Open at admin login

1. Open the live URL; hindi kailangan ng START.bat online.
2. Credentials: `admin-credentials.txt` sa Downloads. First line email, second line password. Keep off the projector/public screenshots.
3. Enter credentials → **Sign in to workspace** → Overview.

Local alternative: START.bat → <http://127.0.0.1:5001>. Local SQLite at cloud Turso records are separate. Fresh ZIP installs generate a different local password; hindi nito pinapalitan ang cloud account.

### Step 2 — Bookkeeper registers member

**Members → Register member**. Required: unique member number, full name, valid-format email at initial password. Password: **10–128 characters**. Optional phone/address; kapag may phone, **exactly 11 digits**, no letters/symbols.

Submit → saved member plus linked login. Ibigay privately sa member ang email/password. Duplicate email/member number is rejected. May **Edit**; Delete is permitted only kung walang capital/application/loan history.

### Step 3 — Bookkeeper posts share capital kung may hulog

Member → **Share capital** → contribution/withdrawal → amount/date, optional reference/notes → submit. Example: ₱1,000 contribution − ₱200 withdrawal = ₱800 capital balance.

Bawal mag-negative ang dated capital balance. Capital is not a loan payment. Wala ring automatic minimum-capital eligibility formula sa code; human admin ang loan decision.

### Step 4 — Member applies

Bookkeeper **Sign out**, then member login. **My applications → Apply for a loan**. Enter principal, annual rate, months, start date at purpose.

**Calculate estimate** is preview only. **Submit application** saves **Pending**, with no loan account yet. Member can apply only for their own record. Current active-loan start date cannot be future-dated.

### Step 5 — Loan Officer reviews

Member Sign out → admin login → **Loan applications** → Pending card. Review principal/purpose and final rate, term at start date.

- **Approve loan:** saves decision and creates exactly one linked loan in a transaction.
- **Reject application:** requires decision reason; creates no loan.
- Already reviewed requests cannot be reviewed again. No automated credit scoring.

### Step 6 — View amortization

Linked loan or **Loan accounts → loan detail**. Show principal, monthly installment, total repayable, paid total, contract balance, schedule at ledger.

Each schedule row has due date, payment, principal portion, interest portion at scheduled principal remaining. First due is one month after start date. Final installment adjusts for centavo rounding.

**Check holidays** suggests collection dates around weekends/holidays; hindi nito binabago ang contractual dates o interest.

### Step 7 — Bookkeeper posts received payment

Correct loan → **Record a payment** → actual received amount/date, optional reference/notes → **Post ledger payment**. Expected: new payment row; updated paid total, next unpaid amount at balance.

Rules: positive amount, at most two decimals, not over the remaining balance, not before start/future date, unique reference. Blank reference gets a generated one. Member cannot post manual payment. Walang ordinary posted-payment edit/delete UI.

Unique reference prevents reuse of that reference. Hindi nito kayang hulaan na duplicate ang cash entry na may different references; check the ledger before retrying. This manual action does not transfer money from a bank/e-wallet.

### Step 8 — Balances at report

Member: **My loans / My share capital**, own records only. Staff: **Reports & ledger → Delinquent loans → As-of date**. Show arrears, oldest unpaid due, days past due, aging, at CSV.

Unpaid installments due strictly before cutoff are overdue. Due-today is not overdue yet. Historical report counts payments through cutoff only, oldest installment first. Aging: Current, 1–30, 31–60, 61–90, 91+ days.

### Step 9 — Logout

**Sign out**, below navigation profile; on phone open the menu first. Expected: login page, no private API access without login. Closing the tab alone is not logout. Session lifetime is configured for four hours.

## 5. Computation examples

```text
P = principal                  n = term in months
r = annual percentage / 1200   A = regular installment
A = P × r / [1 − (1 + r)^(-n)]
At 0%: A = P / n
Monthly interest = previous scheduled principal balance × r
Principal portion = installment − interest
New scheduled principal = previous scheduled principal − principal portion
```

**Bakit 1200?** Divide by 100 para percent to decimal, then by 12 para annual to monthly. 12% annual becomes 0.01 monthly.

### Example A: zero interest

Illustrative inputs lang; hindi automatic na niloload ng guide.

| Item | Value |
|---|---:|
| Principal / rate / term | ₱12,000 / 0% / 12 months |
| Monthly installment | ₱1,000.00 |
| Total scheduled repayment | ₱12,000.00 |
| After ₱1,000 recorded payment | Contract balance ₱11,000.00 |
| If ₱500 lang ang first payment | Balance ₱11,500; next unpaid part ₱500 |

### Example B: with interest

Values reproduced from the actual `Loan(0, 12000, 12, 12)` implementation:

| Item | Computed value |
|---|---:|
| Principal / annual rate / term | ₱12,000 / 12% / 12 months |
| Regular installment | ₱1,066.19 |
| First-month interest | ₱120.00 |
| First-month principal portion | ₱946.19 |
| Scheduled principal after first installment | ₱11,053.81 |
| Last installment, adjusted | ₱1,066.14 |
| Total scheduled repayment | ₱12,794.23 |
| Total scheduled interest | ₱794.23 |
| Contract balance after one ₱1,066.19 payment | ₱11,728.04 |

Reducing ang scheduled principal, kaya bumababa ang interest portion. `Decimal` at `ROUND_HALF_UP` ang centavo computation; final adjustment clears the principal.

### Huwag pagpalitin ang balances

| Balance | Meaning |
|---|---|
| Contract balance | Total scheduled installments including scheduled interest − recorded payments |
| Scheduled principal balance | Principal remaining at a row of the original schedule |
| Share-capital balance | Contributions − withdrawals in the separate equity ledger |

Posting a payment does not rewrite contractual interest. Advance credits reduce contract balance, pero walang early-settlement rebate, penalties, fees or restructuring model. Hindi ito real cooperative policy approval or early-settlement quotation.

### Overdue example

Illustration: start 1 January; first due 1 February; installment ₱1,000. As of 1 February, not overdue yet. As of 2 February without payment, ₱1,000 is overdue by one day. If ₱400 paid through cutoff, arrears ₱600. A payment dated after cutoff is excluded from that historical report.

## 6. Manual versus automatic

| Manual user action | Automatic system work afterward |
|---|---|
| Bookkeeper registers member | Validate/save member plus login |
| Member calculates estimate | Compute only; no loan |
| Member submits | Save Pending request |
| Loan Officer approves | Validate/save decision and linked loan |
| Bookkeeper posts received payment | Save ledger row; recompute balances |
| Admin selects cutoff | Compute matching overdue report |
| User clicks Sign out | Clear authenticated session |

No automatic approval, demo loading, admin login or bank/e-wallet deduction.

## 7. Technical flow at code map

```text
Browser: HTML + CSS + JavaScript interactions
  → HTTP request → Vercel / Flask app.py
  → session, CSRF, role and ownership checks
  → web.py pages / api.py JSON endpoints
  → domain.py business rules + calculations.py mathematics
  → db.py parameterized SQL → Turso online / SQLite locally
  → saved/computed results → HTML or JSON → updated screen
```

| File | Simple explanation | Functions/classes to open |
|---|---|---|
| `app.py` | App factory, security/session, routes, error handling | `create_app`, `session_and_csrf`, `domain_error` |
| `loan_app/web.py` | Pages, login/logout | `login`, `logout`, `home` |
| `loan_app/api.py` | JSON requests; calls business rules | `members`, `loan_applications`, `review_loan_application`, `payments` |
| `loan_app/domain.py` | Member/capital/application/payment/report rules | `member_fields`, `record_share`, `review_application`, `record_payment`, `delinquency` |
| `loan_app/calculations.py` | Formula, schedule, contract ledger | `Loan`, `Ledger`, `monthly_payment`, `amortization_schedule` |
| `loan_app/db.py` | Connections, schema, transactions, initial admin | `connect`, `init_db`, `ensure_admin` |
| `loan_app/auth.py` | Login/role/ownership guards | `signed`, `admin_only`, `owns` |
| `loan_app/services.py` | Holiday cache/API; test checkout HTTP | `HolidayService`, `PaymentService` |
| `loan_app/payments.py` | Reconcile independently verified provider state | `apply_verified_status` |
| `loan_app/clock.py` | Philippine business date on any host | `today` |
| `pipeline/` | Six stages and orchestrator | `PipelineStage`, stage `run()`, `execute_pipeline` |
| `templates/` and `static/` | Structure, design, browser interactions | `base.html`, `style.css`, `app.js` |

### Database relationships

| Table | Content / link |
|---|---|
| `members` | Profile; parent of capital, applications at loans |
| `users` | Email, password hash, role; member login links to one member |
| `share_entries` | Many capital entries for one member |
| `loan_applications` | Request/decision; approved request links to one loan |
| `loans` | Principal, rate, term, start, status; many loans can belong to a member |
| `payments` | Amount/date/reference/source; many payments for one loan |
| `payment_requests` | Provider checkout status; not automatically a confirmed payment |
| `pipeline_records` / `pipeline_runs` | Separate staging calculations and processing logs |
| `app_migrations` | Internal markers; not a business transaction table |

Schedules are computed from loan terms, not separately persisted as one row per installment. ERD: [README section 12](README.md#12-database-setup-and-sample-data).

## 8. Six-stage processing pipeline

**Acquire → Validate → Clean → Process → Store → Serve.** Non-ML project ito; no training/model stage.

| Stage | Actual work | Result |
|---|---|---|
| Acquire | UTF-8 CSV: `source_id`, `principal`, `annual_rate`, `term_months` | Rows; max 1 MB and 2,000 data rows; malformed CSV rejected |
| Validate | Check required ID/types/principal/rate/whole-number term | Valid rows plus rejected row number/reason |
| Clean | Trim text; duplicate source IDs checked with a set | First valid row wins; duplicate count |
| Process | Use Loan formula/classes | Monthly installment and total repayable |
| Store | Save/upsert staging results | `pipeline_records` |
| Serve | Aggregate totals, prepare display/API summary | Summary; orchestrator saves `pipeline_runs` logs |

Staff: **Project tools → Data pipeline**. The supplied CSV is expected to produce **20 unique valid records, 1 duplicate removed, 2 invalid rows**. These input expectations are not current member/loan counts. Show each stage's status, input/output counts, errors and duration.

CSV import does not create operational loans or bypass approval. CSV has no date column; negative principal is caught in Validate. Loan/payment dates are checked separately in domain/calculation rules.

## 9. Syllabus topics at actual code

| Topic | Where / explanation |
|---|---|
| Variables/types/comments/input | Route inputs and validated domain values |
| `+ - * / **` | `monthly_payment` and schedule math |
| `// %` | `add_months`: month offsets to year/month |
| Strings/string methods | `text_field`, `member_fields`, Clean: trim/normalize |
| Selection `if / elif / else` | Input rules, aging buckets, provider fallback |
| `for / while / break / continue` | Schedule, CSV reading, cleaning, pipeline runner |
| Lists/tuples/dictionaries | Schedule rows, stage sequence, request/response objects |
| Sets | `CleanStage.run` and required CSV columns |
| Functions/modules | Reusable domain helpers and separate packages |
| Classes/constructors/instance state | Loan, Ledger, services, stage constructors |
| Protected/private naming | `Ledger._schedule`, `Ledger.__total`, `PaymentService.__key` |
| Inheritance | Stages extend abstract `PipelineStage` |
| Polymorphism | Same `stage.run(records)` call, different stage implementation |
| Exceptions | ValidationError, ConflictError, pipeline/service/database errors |
| try/except/else/finally | Holiday fetch, DB rollback/close, pipeline logging |
| File I/O | CSV input/export, JSON cache/results, local credential file |
| Recursion | `pipeline/base.py:recursive_total`, used by Serve |
| Git/GitHub | Real commits, branches, PRs and CI |

Recursion: empty range returns 0; single item returns itself; otherwise split at midpoint and add the two recursive totals. Balanced splitting: O(n) work, O(log n) depth. A loop could also sum; this is a working use of the course-required recursion. Protected/private naming is convention/name mangling, not encryption.

## 10. REST API, holidays at payments

| API request | Purpose | Permission |
|---|---|---|
| `GET /api/dashboard` | Totals | Staff / owning member |
| `GET /api/members` | List members | Staff |
| `POST /api/members` | Register member/login | Admin / Bookkeeper |
| `PUT /api/members/<id>` | Edit profile | Admin / Bookkeeper |
| `DELETE /api/members/<id>` | Delete history-free member | Admin / Bookkeeper |
| `GET /api/members/<id>/shares` | Capital ledger | Staff read; Admin/Bookkeeper write |
| `POST /api/loan-applications` | Pending request | Member / Admin assisted submission |
| `POST /api/loan-applications/<id>/review` | Approve/reject | Admin / Loan Officer |
| `GET /api/loans/<id>` | Loan/schedule/payments | Staff / owning member |
| `POST /api/loans/<id>/payments` | Received payment | Admin / Bookkeeper |
| `GET /api/reports/delinquent` | Overdue report | Staff |
| `GET /api/holidays/2026` | Calendar with source label | Staff / owning member |
| `GET /api/pipeline-runs` | Processing history | Staff |

Replace `<id>` with an existing permitted ID. State-changing requests need the session's CSRF token; page forms/JavaScript supply it. Safe GET endpoints can be shown in the signed-in browser. Full table: [README section 8](README.md#8-restful-api).

Codes: **200** success/read, **201** created, **204** deleted, **400** invalid, **401** not logged in, **403** not permitted, **404** missing, **409** conflict, **503** unavailable provider/database. Unexpected failures use friendly **500**. JSON errors use an `error` field.

### Holiday API

Python `HolidayService` calls Nager.Holidays v4 for PH holidays with five-second timeout, validates data and caches live results for 24 hours. Failure may use labeled stale-provider cache or calculated `python-holidays` fallback; calculated data is cached for five minutes.

Latest live recheck: HTTP 200, 18 holidays for 2026, provider **Nager.Holidays v4**, `source: live`, no warning. Availability may change. Read the actual label during demo; fallback is not a new external response. Suggested collection dates do not change contractual dues or interest.

### Payment distinction

| Working manual posting | Xendit test checkout: configuration/proof pending |
|---|---|
| Admin records already received amount/date/reference | Server derives checkout amount from stored loan ledger |
| No external money transfer by the app | Provider hosts test checkout; credentials stay backend |
| Updates payment ledger and balance | Verified callback plus independent provider lookup before credit |
| Not provider-success evidence | Needs real sandbox success/failure/cancellation evidence |

`/xendit/webhook` checks callback token and verifies session ID, reference, amount, currency, country and status. Browser redirect alone never posts money. Duplicate verified notifications must not double-credit. `SIMULATED` seed rows and mocked tests are not real provider confirmation.

## 11. Presentation plan at lahat ng kailangang ihanda

### Submission preparation

- Confirm actual slot. PDF schedule: **8–11 December 2026**, optional online **12 December** if announced; hindi ito inyong assigned slot.
- Put live URL in the class-sheet Remarks. Repository About already links to the live site.
- Hosted sample quotas and both roles' logins are verified. Ihanda ang private account file sa Downloads; huwag ipakita ang passwords sa projector.
- Local option `python -m scripts.seed --samples` prepares a separate `instance/presentation.db`: 20 admins, 20 members, 20+ main records. This local option is separate from the hosted samples already loaded via the explicit `--hosted-samples` path. Normal startup never reloads either dataset. Huwag i-reset ang live ledger for rehearsal.
- Complete Xendit/HitPay test setup, verified webhook and transaction proof; use fictional/test details only.
- Confirm true member names, GitHub accounts and feature ownership. Real commits and another member's PR review; no invented/backdated history.
- Prepare slides: problem/users, flow, architecture/pipeline, before/after, tests, contributions and limitations; each presenter named on their part.
- Keep credentials accessible privately; never show passwords or secret keys in public slides/screenshots.
- Rehearse twice on the actual PC, with timer, live URL and internet/local contingency.

### Suggested 14-minute sequence

| Time | What to show |
|---|---|
| 0:00–1:15 | Problem, users, objectives, simple flow |
| 1:15–2:45 | Architecture, relationships, pipeline diagram |
| 2:45–7:45 | Hosted main flow: new account, validation, member login/apply, admin approve, schedule, payment/report, holiday API, configured sandbox; existing sample roles |
| 7:45–10:45 | Live unittest, pip list, pipeline run, local Flask |
| 10:45–12:15 | Before/after desktop/phone; one feature and shared contract tests |
| 12:15–14:00 | GitHub contributions/PRs, README, AI disclosure, limitations |

PDF allowance: **10–15 minutes presentation + 5–10 minutes Q&A**. The three-minute terminal budget allows for the full unittest run; do not run both test runners during a short demo unless time permits. Use prepared sample records, concise explanations and separate browser profiles to fit. Do not mark the sandbox segment done before actual configuration/proof.

**Safe CRUD demo:** create a separate history-free fictional member → edit → delete. Use another member for capital/loan/payment history. Do not delete protected financial records just to demonstrate Delete.

**Rehearsal values only:** unique fictional member number/email, privately chosen password, ₱12,000, 0%, 12 months, today's valid start date. Estimate ₱1,000/month. Enter simulated payments only on your deliberately identified classroom dataset. Fresh loans due next month should not appear overdue today; use prepared historical records for delinquency.

### Local commands

From the project folder; setup commands are for a fresh environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip install pytest==9.2.0
python -m pip list
python -m unittest discover -s tests -v
python -m pytest -q
python -m pipeline.run
python -m scripts.preflight
python app.py
```

Existing environment: no need to reinstall each demo. Built-in **unittest** is required; pytest is additional. This project's local port is **5001**; Flask does not use `python -m http.server`. Stop an existing app server before starting another.

Pipeline CLI deliberately saves staging/run records and `data/processed/last-run.json`; it is not a read-only health check. Keep remote settings unset for local rehearsal unless intentionally using a test cloud database.

Ready tabs/files: admin browser, member browser, Project tools pages, terminal, README, six core files, GitHub Contributors/PR, private login file off projector.

## 12. Possible questions ni sir: 60 practice answers

Use **answer → reason → code/evidence**. Practice 20–40 second answers first; expand only if asked. Walang guarantee na ito mismo ang actual questions.

### A. Problem, users at workflow

**Q1. Ano ang problem na sini-solve?**

Manual loan computations at scattered balances cause errors/disputes. Centralized ang terms, member records at payment history para consistent ang computations at may records na puwedeng i-check.

**Q2. Sino ang users? May separate bookkeeper at loan-officer role?**

Intended operational users are Bookkeeper, Loan Officer and Member, with separate server-enforced permissions. Administrator is an additional owner/staff-management role. Show the role-specific pages and forbidden API checks; do not claim the live upgrade is complete until deployment verification passes.

**Q3. Bakit hindi calculator/Excel lang?**

Beyond computation, may linked applications, approvals, access restrictions, dated payments at reports. Puwede ring gumawa ng solutions sa Excel; ang goal namin ay consistent shared workflow.

**Q4. I-walk through ang system in 30 seconds.**

Bookkeeper registers → member applies → Loan Officer reviews → approved loan gets schedule → Bookkeeper posts received payment → balance/report update. Capital has a separate ledger; rejection creates no loan.

**Q5. Sino ang gumagawa ng account?**

Bookkeeper or Administrator, kasama ang initial password. Walang public self-registration. Saved member record and linked login allow the new member to sign in immediately.

**Q6. Bakit blanko? May error ba?**

Fresh local setup starts empty by design. Current live system already has 20 sample members and loans. Kung blanko ang inaasahang live dashboard, check kung tamang URL/account/environment ang bukas; separate ang local SQLite at cloud Turso. Huwag agad mag-reset ng database.

**Q7. Bakit Pending? Automatic bang naa-approve?**

Pending is a request, no loan yet. Loan Officer must review final terms and click Approve loan or Reject application. Automated ang validation/computation after the decision, hindi ang approval decision.

**Q8. Share capital ba ang pambayad sa loan?**

Hindi automatically. Capital is equity, contribution minus withdrawal; loan payment is repayment of debt. Separate `share_entries` at `payments` tables, at walang capital-based auto-approval rule.

**Q9. Paano kung rejected ang application?**

Saved ang rejection reason and no loan is created. Member may submit a new request. Reviewed requests cannot simply be approved again; no ordinary request-edit/cancellation UI in this version.

**Q10. Ano ang automatic sa system?**

Calculations, validation, saved results and displays after an authorized action. Login, approval, capital entry at manual payment posting require user action; no auto-login/sample loading/money deduction.

### B. Mathematics at reporting

**Q11. Ano ang formula at saan sa code?**

`A = P*r/(1-(1+r)^(-n))`, monthly `r = annual percent/1200`. Open `calculations.py:monthly_payment`, called by `Loan.payment()`.

**Q12. Bakit 1200? Paano kung 0%?**

100 converts percent to decimal; 12 converts annual to monthly. At zero rate, separate `P/n` branch avoids divide-by-zero. ₱12,000 for 12 months is ₱1,000 monthly.

**Q13. Flat-rate interest ba ito?**

Fixed-payment reducing-balance schedule ito. Monthly scheduled interest uses remaining scheduled principal, so interest portion decreases as principal is reduced. Hindi flat interest on original principal every month.

**Q14. Contract balance versus principal balance?**

Contract balance includes all scheduled repayments minus actual payments. Scheduled principal balance is remaining principal at a schedule row. Hindi iyon automatic early-settlement quotation.

**Q15. Bakit Decimal at may last-payment adjustment?**

Controlled centavo rounding via ROUND_HALF_UP. Monthly rounding may leave cents, so the last installment clears remaining scheduled principal exactly. See section 5 values.

**Q16. Ano ang valid loan limits?**

Principal ₱1–₱100,000,000 with up to two decimals; annual rate 0–100% with up to four decimals; whole-number term 1–360 months. Technical limits ito, not approved real cooperative lending policy.

**Q17. Paano ang January 31 at partial/advance payment?**

`add_months` clamps dates to the last valid day of the target month. Partial/advance credits reduce contract balance and are allocated oldest-first for next unpaid installment; walang recalculated interest rebate.

**Q18. Puwede bang overpayment? Kailan paid ang loan?**

Overpayment is rejected by `record_payment`. Full contractual payment brings balance to zero and status to paid. Walang modeled excess-credit account or early-settlement discount.

**Q19. Paano ninyo nalalaman na delinquent?**

Unpaid scheduled installment with due date strictly before As-of cutoff. Payments through cutoff apply oldest-first; arrears, oldest unpaid due, days past due at aging are computed. Due-today is not overdue yet.

**Q20. May penalties, grace period o restructuring?**

Wala. Delinquency is reporting, not an automatic penalty engine. Hindi kami nag-claim ng fees, rebates, credit scoring, restructuring or legal eligibility calculations.

### C. Validation, database at security

**Q21. Paano kung baguhin ng member ang loan ID sa URL?**

Backend session/role/ownership checks use `signed`, `admin_only` and `owns`. A member must match the record's member_id; guessing an ID does not authorize access.

**Q22. Plain-text ba ang passwords?**

Database stores `generate_password_hash` output, verified with `check_password_hash`. A private initial-credential file exists locally but is excluded from Git, ZIP and public deployment source.

**Q23. Bakit 11 digits ang phone? Required ba ang 09?**

Specified rule: optional blank, otherwise `[0-9]{11}` in Python and browser checks. No extra required 09 prefix or SIM/carrier verification is implemented. Format check only.

**Q24. Bakit may Python validation kung may HTML na?**

Browser checks can be bypassed by direct requests. Python is the authoritative validation before saving, including dates, amounts, role, ownership and history restrictions.

**Q25. Bakit SQL placeholders?**

Parameter binding keeps supplied values separate from SQL syntax. Huwag ikabit ang user input sa query string through concatenation. See `db.execute(..., parameters)` in the domain/API code.

**Q26. Ano ang transaction?**

Related changes should succeed together or roll back together, such as approval plus linked-loan creation. The app uses immediate write transactions, commit/rollback and unique constraints in its supported database model.

**Q27. Paano kung double-click Approve o duplicate payment?**

Reviewed applications cannot create another linked loan; repeated reference is rejected. Pero two manual entries with different references are not automatically recognized as the same cash, kaya i-check ang ledger before retry.

**Q28. Bakit hindi ma-delete? Paano kung wrong payment?**

Members with capital/application/loan history and loans with payment/checkout history are protected. No ordinary posted-payment edit/delete/reversal UI exists. Verify first; proper authorized correction/reversal is future work, not silent deletion.

**Q29. Ano ang session at CSRF? Logout ba ang close-tab?**

Session identifies the logged-in user; CSRF checks state-changing requests belong to that browser session. Sign out clears authentication; close-tab alone does not. Production uses Secure, HttpOnly and SameSite cookie settings.

**Q30. Ready na ba for real cooperative funds?**

Academic model pa rin. No complete password recovery, MFA, dedicated login rate limiter or full immutable audit/reversal system. Further operational/security/policy review is needed before real-money use.

**Q31. Decimal ba ang database storage?**

Calculations use Decimal and normalized cents, but current numeric columns are REAL. For production financial storage, integer centavos or fixed-scale decimal schema plus tested migration is a better next step.

**Q32. Anong date/timezone ang gamit?**

`loan_app/clock.py:today()` uses Asia/Manila for business dates. Hindi host defaults ang basehan ng future-date validation at report cutoffs.

### D. OOP, pipeline, exceptions at recursion

**Q33. Saan ang classes/objects/constructor?**

Loan holds terms and methods; Ledger groups schedule and payments. `Ledger.__init__` sets state; services and stages also instantiate objects. Open `Loan(...).schedule(...)` as a concrete example.

**Q34. Ano ang protected/private variable? Secure encryption ba iyon?**

`_schedule` signals internal use; `__total` and `__key` use Python name mangling. Naming convention ito, not encryption or a substitute for authorization.

**Q35. Saan ang inheritance at polymorphism?**

Stages inherit abstract `PipelineStage` and override `run`. The orchestrator calls the same interface for different stage objects; each performs its own behavior. Show base class and `AcquireStage.run`.

**Q36. Explain six stages at isang bad row.**

Acquire reads CSV; Validate logs invalid rows/reasons; Clean trims/removes duplicates; Process computes; Store saves staging; Serve summarizes. Negative principal is rejected by Validate, and valid rows can continue.

**Q37. Automatic bang actual loan ang imported CSV?**

Hindi. Results are staging rows in pipeline_records. Operational loans still go through application/review. CSV has no date column; loan/payment form dates have separate validation.

**Q38. Paano duplicates at repeated imports?**

Clean uses a set of trimmed source IDs: first valid row wins within input. Store upserts an existing staging ID across runs. Deduplication and database update are different steps.

**Q39. Show a custom exception: raised saan, caught saan?**

`validate_terms` raises ValidationError; app error handler gives 400/message. ConflictError covers duplicates/protected state. PipelineError is caught by `execute_pipeline` and recorded in run logs; service/database errors can return 503.

**Q40. Saan ang try/except/else/finally?**

Holiday fetch has success/fallback branches; DB rolls back on error and closes in finally. Pipeline finally records duration even when a stage fails.

**Q41. Saan ang recursion at base case?**

`recursive_total` in pipeline/base.py is used by Serve. Empty range returns 0, one-item range returns that value; otherwise split and add recursive left/right results. Balanced range splitting has O(n) work and O(log n) depth.

**Q42. Bakit maraming files? May file I/O ba talaga?**

Routes, rules, math, stages, tests and docs have separate purposes, at required ang pipeline modules/comparison. CSV read/export, JSON cache/results and credential file are real I/O. Walang machine learning because deterministic loan calculation ang case.

### E. REST API, holidays at payment provider

**Q43. Ano ang sariling REST API ninyo?**

Resource endpoints under /api used by our pages. GET reads, POST creates/submits, PUT updates, DELETE removes allowed records. JSON bodies/responses and proper codes are listed in README section 8.

**Q44. Difference ng 400, 401, 403 at 409?**

400 invalid input; 401 not logged in; 403 not allowed; 409 duplicate/conflicting/protected state. Example: member approval attempt gets 403; repeated approved request gets 409.

**Q45. External API ninyo at bakit relevant?**

Nager.Holidays gives PH holidays for suggested collection dates. Backend HolidayService calls it and reports live/cache/calculated provenance. Latest check returned 18 live holidays for 2026.

**Q46. Paano kapag slow/down? Tanggal ba ang overdue kapag holiday?**

Five-second timeout plus labeled cache/calculated fallback; controlled error if unusable. Suggestions do not alter contract dates/interest/delinquency rules. No silent holiday grace period.

**Q47. Working na ba ang Xendit?**

Test credentials are configured privately on Vercel. Actual checkout creation/status lookup passed with an uncompleted ACTIVE test session; 93 automated tests passed. Actual successful/failed/cancelled payment outcome proof remains pending. Manual posting works now. SIMULATED rows, delivery tests and mock success are not completed provider payments.

**Q48. Paano malalaman na totoong paid? Bakit hindi redirect?**

Verify callback token, then independently query provider and match session ID, reference, amount, currency, country and COMPLETED status. Only then post once. A browser redirect can be visited without proving payment.

**Q49. Bakit server-derived amount? Paano repeated/cancelled/pending checkout?**

Browser values can be edited, so checkout amount comes from stored ledger. Reconciliation/reference prevents duplicate credit; cancelled/expired/unconfirmed does not post. ACTIVE test checkout blocks competing manual entry until verified/reconciled.

**Q50. Bakit mocked ang external API sa tests?**

Para deterministic, mabilis and not dependent on internet/provider quotas. Real integration tests are separate. Mock tests prove controlled code behavior, not actual provider connectivity or successful money transfer.

### F. Deployment, tests, requirements at contributions

**Q51. Bakit Vercel/Turso kung SQLite ang suggested stack?**

Vercel hosts Flask; local development uses SQLite. Online uses a Turso-engine remote database with SQLite-compatible SQL through the Python serverless driver, so ledger data is outside temporary function files. Hindi local SQLite file ang durable online database.

**Q52. Bakit hindi GitHub Pages o python -m http.server? Python-only ba?**

Static serving cannot run Flask sessions, SQL or APIs. Python handles backend, processing and tests. JavaScript is browser UI; Node-based Vercel CLI is deployment tooling only, not our backend/data processor/test runner.

**Q53. Paano napatunayang persistent ang data?**

A committed internal marker survived a real production redeployment; admin login still worked. Marker removed afterward. Core writes were separately verified in a disposable Turso database, then that database was deleted.

**Q54. Bakit virtual environment? pip list versus pip freeze?**

Virtual environment isolates dependencies. pip list is a readable package list; pip freeze prints version-pin style output. Runtime dependencies stay in requirements.txt; built-in unittest is required and pytest is extra.

**Q55. Ano ang tests at limitations ng proof?**

90 unit tests cover formulas, boundaries, stages, roles, ledger rules, safe sample loading and mocked services; CI passed Python 3.11/3.14. Browser/cloud checks verify additional behavior. No suite proves zero bugs or real-banking/legal readiness.

**Q56. Satisfied na ba lahat ng school requirements?**

Core features, deployment and hosted sample quotas are verified. Pending ang actual sandbox-payment proof, authentic contributions/review, class-sheet link and final rehearsal. SIMULATED checkout rows are not proof of actual provider payment.

**Q57. Bakit 20 admins kung one admin ang normal setup?**

PDF requires at least 20 users per actual role for presentation. Actual roles are Administrator, Bookkeeper, Loan Officer and Member. Local presentation has 20 in each (80 total); the verified hosted system has 21 admins including the owner, 20 bookkeepers, 20 loan officers and 20 members (81 total). Live role migration is complete and verified. The prepared local four-role dataset satisfies the quota; hosted role/count verification also passed; daily operations do not require that many admins. Samples were explicitly loaded once, with backup and original account preservation; they are never auto-loaded on startup.

**Q58. Gumamit ba ng AI? Ano ang actual contribution ninyo?**

Yes, disclosed in README. Each member must truthfully identify personally reviewed/authored work, real commits and explain the whole system. Do not invent ownership or backdate history; a late upload cannot recreate weeks of work.

**Q59. Ano ang AI slop versus engineered comparison?**

Separate unreviewed first pass is under ai-slop; final app adds reviewed rules, validation, errors, responsive design and tests. Same eight contract checks show baseline failures/final passes. Screenshots are evidence; baseline server is not deployed publicly.

**Q60. Biggest limitation at next improvement?**

Academic fixed-contract model with no fees/rebate/restructuring, full reversal/audit or password-recovery workflow. First finish submission gaps; later add approved policies, stronger security/operations, appropriate money storage and tested correction/backup procedures.

## 13. Troubleshooting during demo

| Nangyari | Gawin / explain |
|---|---|
| Wrong password | Check correct role and live/local credentials; keep file off projector |
| Wrong pages/no Apply | Check role; admin/member navigation differs |
| Pending, no loan | Human review required; estimate is not approval |
| Empty delinquent report | Check due dates/cutoff; future-due loan is correctly current |
| 400 | Read and correct validation message |
| 401/login redirect | Log in again |
| 403 | Wrong role or another member's record |
| 409 | Duplicate/reviewed/protected record |
| 503 | Controlled unavailability; refresh ledger before retry, do not assume a write failed |
| Source says calculated/cache | State actual provenance; not a new provider response |
| Checkout card missing | Actual provider test configuration absent |
| Port 5001 occupied | Stop known old app server; avoid duplicate previews |
| Local records absent online | Separate databases; use intended environment |
| Delete refused | History protection; use history-free demo record |

## 14. Final checklist at practice method

- [ ] Live URL/health/login pass before presenting.
- [ ] Full workflow demonstrated on actual hosted presentation database.
- [x] 20 sample users per actual role and 20+ rows per main table verified online, fictional data only.
- [ ] New account logs in immediately; existing sample roles work.
- [ ] Show validation, Edit and allowed Delete without destroying financial history.
- [ ] Holiday source/fallback and timeout can be explained.
- [ ] Sandbox checkout actually works; verified webhook and success/failure/cancellation proof ready.
- [ ] Run unittest, pip list, pipeline and local Flask live.
- [ ] Architecture, pipeline and before/after pages ready; show architecture light/dark and phone layout.
- [ ] Real contributions/peer-reviewed PRs; no committed credentials.
- [ ] README 17 sections, true contributors and AI disclosure complete.
- [ ] Slides, class-sheet URL, actual slot and assigned presenters confirmed.
- [ ] Two timed rehearsals; each member practiced independent Q&A.

**Practice method:** member A asks, member B answers in 20–40 seconds, then opens the actual function/screen. Rotate until everyone can explain the whole system. Kapag hindi alam, sabihin nang maikli; huwag gumawa ng invented behavior.

**Honest readiness statement:** “Working at deployed na ang core system, with verified hosted samples, recorded tests and cloud checks. Complete school readiness depends on finishing sandbox-payment, authentic contribution and presentation requirements.”

## Updated role matrix and rehearsal order

| Action | Administrator | Bookkeeper | Loan Officer | Member |
|---|---|---|---|---|
| Create staff accounts | Yes | No | No | No |
| Register/edit member | Yes | Yes | No | No |
| Post share capital / payment | Yes | Yes | No | No |
| Submit own application | Assisted on behalf of a member | No | No | Yes |
| Review applications / unpaid loan terms | Yes | No | Yes | No |
| Read portfolio / reports | All | All | All | Own records only; no staff report |

Rehearse using four separate logins: Administrator creates staff → Bookkeeper registers member and capital → Member submits Pending → Loan Officer approves → Bookkeeper posts payment → Member verifies own balance → staff checks delinquency/CSV → sign out. Tests exercise forbidden operations directly, so hiding a button is not the security boundary.

Updated hosted-role evidence verifies all four roles. The owner approved maintenance; cloud rollback rehearsal and private-copy migration both passed before the schema upgrade. All 80 sample logins plus the owner were verified after deployment. A role label or 20 sample records alone does not demonstrate working permission separation.


### Final rehearsal and remaining account steps

Use section 19 of `LOCAL_SETUP_AND_DEPLOYMENT.md` for the ten-minute Taglish defense, exact fresh-clone commands and genuine PR #2 review steps. Section 14 now includes first-time Xendit signup, private Vercel test-key setup and a five-scenario evidence table. All three GitHub accounts are confirmed; Kent and Cristopher's visible commits are README changes. Explain actual personal work accurately. A real teammate review and actual sandbox outcomes remain required.
