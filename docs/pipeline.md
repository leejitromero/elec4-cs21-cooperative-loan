# Loan import pipeline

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

The first six boxes form the CSV processing path. The holiday path enriches live loan schedules separately; it does not alter imported monetary calculations.

| Stage / module | Input | Output / failure behavior |
|---|---|---|
| `AcquireStage`, `pipeline/acquire.py` | UTF-8 CSV, at most 1 MB and 2,000 rows | Dict records with normalized header names; malformed file raises `PipelineError` |
| `ValidateStage`, `pipeline/validate.py` | Required columns and raw row values | Valid rows plus line-numbered errors; principal 1–100,000,000 with cent precision, rate 0–100%, integral term 1–360 |
| `CleanStage`, `pipeline/clean.py` | Valid rows | Trimmed values; a set removes duplicate source IDs and keeps the first valid occurrence |
| `ProcessStage`, `pipeline/process.py` | Clean loan terms | `Loan` calculates monthly installment and full scheduled repayment |
| `StoreStage`, `pipeline/store.py` | Calculated records | Transactional upsert into the analytical staging table; repeated source IDs update rather than multiply records |
| `ServeStage`, `pipeline/serve.py` | Stored records | Balanced recursive totals, valid count and JSON summary |

`pipeline/run.py:execute_pipeline()` calls the shared `run()` interface polymorphically. It times every stage and saves status, records in/out, rejected rows and errors in `pipeline_runs`. An invalid row does not stop valid rows. A stage failure stops further stages and is still recorded. Staging writes commit independently of the run log; this is a small batch workflow, not a distributed all-or-nothing import. There is no automatic insertion into live loan or payment tables.

```powershell
python -m pipeline.run
python -m pipeline.run data/raw/loans.csv
```

The CLI also writes `data/processed/last-run.json`. The sample contains 23 data rows: 20 valid unique records, one duplicate, and two invalid rows. Successful processing produces 20 staging records, logs two rejections and removes one duplicate.

The web page calls `POST /api/pipeline-runs`, then displays the last saved run from `GET /api/pipeline-runs`. The six-stage HTML/CSS diagram matches the Mermaid path above without requiring a CDN.
