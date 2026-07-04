# Invoice-to-Payment Reconciliation — API + Workflow Automation

**Author:** Lavanya Kunche
**Tools:** Python, Flask (REST API), requests, PyYAML, fuzzy string matching, Excel
**Relevance:** Built specifically to demonstrate the parts of a finance/AI-automation analyst
role that a spreadsheet alone can't show: **API integration, workflow orchestration, and using
a lightweight AI technique to solve a real data-quality problem.**

## The problem
Vendor invoice data almost never matches your internal systems cleanly — vendor names are
typed inconsistently, PO references get mistyped, amounts drift slightly from quantity/price
changes. Manually reconciling every invoice against its purchase order doesn't scale. This
project builds an automated three-way match pipeline (Invoice ↔ PO ↔ Vendor Master) that
handles that messiness instead of failing on it.

## Architecture
```
┌─────────────────┐        ┌────────────────────────┐        ┌──────────────────┐
│  Mock ERP API    │  REST  │  Workflow Orchestrator  │        │  Excel Dashboard  │
│  (Flask)         │◄──────►│  (config-driven, YAML)  │──────► │  (KPIs, charts,   │
│  /vendor-master  │        │  1. Fetch data via API  │        │   audit log)      │
│  /purchase-orders│        │  2. AI fuzzy vendor match│       │                   │
│  /invoices       │        │  3. Three-way match      │       │                   │
└─────────────────┘        │  4. Classify exceptions  │        └──────────────────┘
                            │  5. Route for approval   │
                            │  6. Log audit trail       │
                            └────────────────────────┘
```

## Files
- `api_server.py` — Flask REST API simulating a vendor portal / ERP system (`/vendor-master`, `/purchase-orders`, `/invoices/pending`)
- `workflow_config.yaml` — the workflow definition (steps, thresholds, tolerances) — same pattern as a Power Automate or Airflow DAG config
- `workflow_orchestrator.py` — the orchestration engine: calls the API, runs AI-assisted fuzzy vendor matching, performs three-way matching, classifies exceptions, routes them, and writes a full audit trail
- `generate_data.py` — generates vendor master, purchase orders, and realistically messy incoming invoices (name variants, amount drift, missing/malformed PO refs, rogue invoices with no PO at all)
- `dashboard/Invoice_Automation_Dashboard.xlsx` — 4-tab workbook: reconciliation results, full workflow run log (step-by-step timing, for auditability), disposition/department summary, and a KPI dashboard
- `logs/run_log.json` — machine-readable audit trail of every pipeline run

## The AI-assisted step
Vendor names arrive as free text ("Alpha Supplies Ltd" vs "ALPHA SUPPLIES LTD." vs "Alpha
Supplies Limited"). Exact-match joins fail here. The pipeline uses string-similarity scoring
(`difflib.SequenceMatcher`) to resolve each invoice's vendor name against the vendor master,
with a configurable confidence threshold — anything below the threshold is routed for manual
review rather than guessed. It's a lightweight, explainable AI technique deliberately chosen
over a black-box model, since **explainability matters when a controls team has to audit why
an invoice was auto-approved.**

## Results from this run
- **435 invoices processed** through the pipeline in under half a second of compute time
- **58.4% straight-through processing rate** — more than half of invoices required zero human touch
- **~87% estimated reduction in processing time** vs. a fully manual 12-minutes-per-invoice baseline
- **125 exceptions routed** automatically to the correct department queue instead of a single unsorted pile
- Average vendor-name match confidence of 90.1%, with anything below the 82% threshold correctly held back for review instead of being force-matched

## How to reproduce
```bash
pip install flask requests pyyaml pandas openpyxl
python generate_data.py                 # creates vendor/PO/invoice source data
python api_server.py &                  # starts the mock ERP API on :5055
python workflow_orchestrator.py         # runs the full pipeline against the API
python build_dashboard.py               # builds the Excel dashboard from the results
```

## Why this maps to the role
| JD requirement | Where it's demonstrated |
|---|---|
| Exposure to APIs / integrations | Flask REST API + `requests`-based consumption |
| Workflow orchestration tools | YAML-defined, config-driven multi-step pipeline |
| Experimenting with AI technologies | Fuzzy-matching-based vendor resolution, with explainable confidence thresholds |
| Governance / audit in regulated environments | Full step-by-step run log, exception routing, no silent auto-approvals |
| Bridging business & technology | Automation-impact metrics translated into time-saved business case |
