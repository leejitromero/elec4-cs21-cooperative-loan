# CS-21: madaling flow at presentation guide

Ang **Cooperatives Loan Amortization and Member Ledger** ay para mabawasan ang manual computation errors at maging malinaw ang member, utang at payment history.

Para sa actual clicks/login/logout: [USER_GUIDE.md](USER_GUIDE.md). Normal startup: **one admin, zero operational records**. Walang automatic login, approval o sample loading.

## 1. Ito lang muna ang tandaan

**Register member → Apply → Approve → Compute schedule → Post payment → View balance/report.**

| Sino? | Gagawin |
|---|---|
| Admin / bookkeeper / loan officer | Register member/password; record capital; review application; post received payment; view delinquency |
| Member | Log in using assigned account; apply; view own capital, schedule, payments and balance |
| System | Validate, save, compute and update displays after an authorized action |

Share capital is separate from loan repayment. Pending requests require manual admin approval.

## 2. Anim na core files muna ang aralin

| File | Simpleng explanation |
|---|---|
| `app.py` | Binubuo ang Flask app, security/session at error handlers; fresh local startup creates schema and one admin. |
| `loan_app/web.py` | Ipinapakita ang pages/forms; manual login at logout. |
| `loan_app/api.py` | Tumatanggap ng form requests; checks role; calls business functions; returns JSON. |
| `loan_app/domain.py` | Business rules: members, capital, applications, approvals, payments and delinquency. |
| `loan_app/calculations.py` | Loan/Ledger classes, formula, schedule, validation and balance computations. |
| `loan_app/db.py` | Tables, database connections/transactions and one-admin initialization. |

`templates/` = page structure; `static/style.css` = design; `static/app.js` = form submission and interactions. Optional sample generation lives in `scripts/seed.py`; hindi tumatakbo sa normal startup.

**Approval:** click Approve loan → browser sends decision/terms → API checks admin → domain checks Pending → saves decision and one linked loan atomically → loan detail displays computed schedule.

**Payment:** click Post ledger payment → API checks admin → domain checks amount/date/reference/balance → saves one payment → detail recomputes total paid and remaining balance. Preserved ang old entries.

## 3. Formula na dapat maintindihan

`A = P × r / (1 − (1 + r)^(-n))`

- `P`: principal o hiniram na amount.
- `r`: monthly rate = annual percentage / 1200.
- `n`: bilang ng buwan.
- `A`: regular monthly installment.

Zero interest: `A = P / n`. Decimal ang gamit para sa centavo rounding. Monthly interest = remaining principal × monthly rate. Principal portion = installment − interest. Huling installment adjusts to clear principal.

Halimbawa lang sa explanation, hindi preloaded record: ₱12,000 at 0% for 12 months = ₱1,000/month. After a ₱1,000 payment, ₱11,000 ang contract balance. Sa may interest, kasama ang scheduled interest sa total repayable.

## 4. Bakit may ibang folders?

| Folder | Bakit kailangan |
|---|---|
| `pipeline/` | Required six separate stages: Acquire, Validate, Clean, Process, Store, Serve |
| `tests/` | Checks para sa computation, roles, ledger and workflow |
| `docs/` | Required diagrams and actual verification output |
| `ai-slop/` | Required first-pass versus engineered comparison, separate from working app |
| `scripts/` | Checks, evidence, packaging and optional dataset preparation |
| `data/raw/` | Pipeline CSV, hindi automatic na actual member loans |

Hindi inalis ang required modules. Pinasimple ang daily flow at normal startup. Hidden sa VS Code ang generated dependencies/caches/backups. Daily use: **START.bat + USER_GUIDE.md**.

## 5. Syllabus topics

| Topic | Gamit |
|---|---|
| Arithmetic operators | Interest, monthly payment, balance and date arithmetic |
| Loops | Monthly installments and CSV rows |
| Functions | Reusable validation, registration, review and reports |
| Classes/objects | Loan, Ledger, services and pipeline-stage objects |
| Exceptions | Friendly invalid-input, conflict and provider-failure errors |
| File I/O | CSV import/export, credential file, holiday cache, test reports |
| Inheritance/polymorphism | Six stages extend PipelineStage with their own run() |
| Recursion | pipeline/base.py:recursive_total, used in pipeline summary |

Six stage modules at recursion stay because the supplied guide requires them. Hindi sila dinadaanan ng admin sa bawat loan.

## 6. Suggested 13-minute presentation

| Oras | Ipakita |
|---|---|
| 0:00–1:00 | Problem, intended users and six-step flow |
| 1:00–2:15 | Architecture, database relationships, actual deployment status |
| 2:15–3:45 | Manual admin login; member registration/profile edit; share capital |
| 3:45–5:15 | Sign out; member login; estimate; submit; show Pending |
| 5:15–6:30 | Sign out; admin login; review; Approve loan; linked schedule |
| 6:30–7:45 | Payment; balance; protected history; delinquency cutoff and CSV |
| 7:45–9:00 | Six-stage pipeline, duplicate removal, rejected rows and saved result |
| 9:00–10:15 | pip list; tests; Python server command; explain Flask |
| 10:15–11:30 | Before/after desktop, phone and calculator; same 8 contract tests |
| 11:30–13:00 | Course map, README, actual GitHub contributions and AI disclosure |

Use two browser profiles or Sign out before switching roles. Enter made-up practice inputs during rehearsal; normal startup never creates them. Show Reject application on another request with a reason. Use a separate history-free member/unpaid loan for delete CRUD; never delete paid history.

If the instructor requires actual sandbox-payment proof, use your own test-provider account and deployed HTTPS webhook: [setup and proof](DEPLOYMENT.md#7-xendit-sandbox-setup-and-proof). A mocked test or SIMULATED row is not actual provider confirmation.

## 7. Commands and submission status

From the project folder with environment activated; otherwise use `.venv/Scripts/python.exe` instead of `python`:

```powershell
pip list
python -m unittest discover -s tests -v
python -m pytest -q
python -m scripts.preflight
python -m pipeline.run
python app.py
```

Locally passed: **80 unit tests and 16 grouped browser checks**. Browser checks start empty, create isolated practice records, then remove the temporary database. Main records are untouched.

The PDF additionally requires **20 sample users per actual role and 20+ main records**. A clean normal database does not meet that quota. Optional separate preparation is in [README section 12](README.md#12-database-setup-and-sample-data); use it only when preparing for class.

Repository: [elec4-cs21-cooperative-loan](https://github.com/leejitromero/elec4-cs21-cooperative-loan). [Actual GitHub CI proof](https://github.com/leejitromero/elec4-cs21-cooperative-loan/actions/runs/47624645704) passed on Python 3.11 and 3.14.

**Live system:** [elec4-cs21-cooperative-loan.vercel.app](https://elec4-cs21-cooperative-loan.vercel.app), deployed on 6 December 2026 with persistent Turso storage. Use the original admin account file for login. The cloud starts clean, and local records are separate. Actual deployment evidence is in [docs/deployment-results.json](docs/deployment-results.json).

**External work pending:** genuine group contributions and peer-reviewed PRs; required presentation dataset; class-sheet link; actual Xendit sandbox proof if required. Confirm full contributor names and presentation schedule with the instructor.

## 8. Practice answers

- **May admin?** Oo. One admin ang clean local setup; ito rin ang bookkeeper/loan-officer workspace.
- **Bakit Pending?** Request pa lang. Manual admin approval muna bago loan creation.
- **Ano ang automatic?** Computation/display after valid action. Login, approval and payment posting are manual.
- **Bakit bawal delete ng paid loan?** Pinoprotektahan ang financial history na basehan ng balance/report.
- **Bakit empty delinquent report?** Walang loan, wala pang overdue, o paid na ang due installments before cutoff.
- **Bakit hindi one Python file?** Separate pages, rules and math are easier to find, test and explain; separate pipeline stages are required.
- **Deployed na?** Oo. Live sa Vercel; Turso ang permanent database. Localhost is a separate local preview. Manual login, approval and payment posting pa rin.
