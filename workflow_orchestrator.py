"""
Invoice-to-Payment Reconciliation — Workflow Orchestrator
Author: Lavanya Kunche

Reads workflow_config.yaml (step definitions) and executes each step against
the mock ERP API, exactly like a Power Automate / Airflow pipeline would.

Pipeline:
  1. Fetch vendor master, purchase orders, and pending invoices via REST API
  2. AI-assisted fuzzy vendor-name resolution (string similarity — handles
     the "Alpha Supplies Ltd" vs "ALPHA SUPPLIES LTD." problem that breaks
     naive exact-match joins in real vendor portals)
  3. Three-way match: Invoice <-> PO <-> Vendor Master on reference, quantity, amount
  4. Exception classification: Auto-Approved / Needs Review / Rejected
  5. Audit trail logging (every step timed and recorded for compliance traceability)

Also computes automation-impact metrics (straight-through-processing rate,
estimated time saved vs. manual processing) — the business case a finance
automation analyst would need to present to stakeholders.
"""

import requests
import yaml
import json
import time
from datetime import datetime
from difflib import SequenceMatcher

API_BASE = "http://127.0.0.1:5055"
MANUAL_MINUTES_PER_INVOICE = 12  # baseline: avg time for a human AP clerk to process one invoice manually

run_log = []


def log_step(step_id, description, status, detail, duration_sec):
    entry = {
        "step_id": step_id,
        "description": description,
        "status": status,
        "detail": detail,
        "duration_sec": round(duration_sec, 3),
        "timestamp": datetime.now().isoformat(timespec='seconds'),
    }
    run_log.append(entry)
    print(f"[{entry['timestamp']}] {step_id:<25} {status:<8} {duration_sec:.3f}s  {detail}")


def similarity(a, b):
    return SequenceMatcher(None, a.lower().strip(), b.lower().strip()).ratio()


def run_workflow():
    with open('workflow_config.yaml') as f:
        config = yaml.safe_load(f)

    print(f"=== Running workflow: {config['workflow_name']} ===\n")

    # Step 1-3: API fetches
    t0 = time.time()
    vendor_master = requests.get(f"{API_BASE}/api/v1/vendor-master").json()['data']
    log_step('fetch_vendor_master', 'Pull vendor master', 'SUCCESS', f"{len(vendor_master)} vendors", time.time() - t0)

    t0 = time.time()
    purchase_orders = requests.get(f"{API_BASE}/api/v1/purchase-orders").json()['data']
    log_step('fetch_purchase_orders', 'Pull purchase orders', 'SUCCESS', f"{len(purchase_orders)} POs", time.time() - t0)

    t0 = time.time()
    invoices = requests.get(f"{API_BASE}/api/v1/invoices/pending").json()['data']
    log_step('fetch_pending_invoices', 'Pull pending invoices', 'SUCCESS', f"{len(invoices)} invoices", time.time() - t0)

    po_by_number = {po['po_number']: po for po in purchase_orders}
    threshold = config['steps'][3]['similarity_threshold']

    # Step 4: AI-assisted fuzzy vendor resolution
    t0 = time.time()
    resolved_count = 0
    for inv in invoices:
        best_match, best_score = None, 0.0
        for v in vendor_master:
            score = similarity(inv['invoice_vendor_name'], v['vendor_name'])
            if score > best_score:
                best_match, best_score = v, score
        inv['resolved_vendor_id'] = best_match['vendor_id'] if best_score >= threshold else None
        inv['vendor_match_score'] = round(best_score, 3)
        if inv['resolved_vendor_id']:
            resolved_count += 1
    log_step('resolve_vendor_identity', 'Fuzzy vendor name resolution', 'SUCCESS',
              f"{resolved_count}/{len(invoices)} vendor names resolved (threshold={threshold})", time.time() - t0)

    # Step 5: Three-way match
    t0 = time.time()
    tolerance = config['steps'][4]['tolerance_pct']
    for inv in invoices:
        po = po_by_number.get(inv['po_reference'])
        if not po:
            inv['match_status'] = 'NO_PO_MATCH'
            continue
        if po['vendor_id'] != inv['resolved_vendor_id']:
            inv['match_status'] = 'VENDOR_MISMATCH'
            continue
        qty_ok = inv['quantity_billed'] <= po['quantity']
        amt_diff_pct = abs(inv['invoice_amount'] - po['po_amount']) / po['po_amount']
        amt_ok = amt_diff_pct <= tolerance
        if qty_ok and amt_ok:
            inv['match_status'] = 'MATCHED'
        elif not qty_ok:
            inv['match_status'] = 'QTY_MISMATCH'
        else:
            inv['match_status'] = 'AMOUNT_MISMATCH'
    matched = sum(1 for i in invoices if i['match_status'] == 'MATCHED')
    log_step('three_way_match', 'Invoice-PO-Vendor matching', 'SUCCESS', f"{matched}/{len(invoices)} fully matched", time.time() - t0)

    # Step 6: Exception classification
    t0 = time.time()
    for inv in invoices:
        if inv['match_status'] == 'MATCHED':
            inv['disposition'] = 'AUTO_APPROVED'
        elif inv['match_status'] in ('AMOUNT_MISMATCH', 'QTY_MISMATCH', 'VENDOR_MISMATCH'):
            inv['disposition'] = 'NEEDS_REVIEW'
        else:
            inv['disposition'] = 'REJECTED'
    dispositions = {}
    for inv in invoices:
        dispositions[inv['disposition']] = dispositions.get(inv['disposition'], 0) + 1
    log_step('classify_exceptions', 'Bucket invoices by disposition', 'SUCCESS', json.dumps(dispositions), time.time() - t0)

    # Step 7: Route for approval (simulated — grouping by department)
    t0 = time.time()
    review_queue = {}
    for inv in invoices:
        if inv['disposition'] == 'NEEDS_REVIEW':
            review_queue.setdefault(inv['department'], []).append(inv['invoice_id'])
    log_step('route_for_approval', 'Route exceptions to department queues', 'SUCCESS',
              f"{sum(len(v) for v in review_queue.values())} items routed across {len(review_queue)} departments", time.time() - t0)

    # Step 8: Audit trail
    t0 = time.time()
    with open('data/reconciliation_results.json', 'w') as f:
        json.dump(invoices, f, indent=2)
    log_step('log_audit_trail', 'Persist run results', 'SUCCESS', 'data/reconciliation_results.json written', time.time() - t0)

    # ---- Automation impact metrics ----
    auto_approved = dispositions.get('AUTO_APPROVED', 0)
    total = len(invoices)
    stp_rate = auto_approved / total
    manual_minutes = total * MANUAL_MINUTES_PER_INVOICE
    automated_minutes = total * 0.4 + dispositions.get('NEEDS_REVIEW', 0) * 4  # est. residual manual review time
    time_saved_pct = (manual_minutes - automated_minutes) / manual_minutes

    metrics = {
        "total_invoices": total,
        "straight_through_processing_rate": round(stp_rate, 4),
        "dispositions": dispositions,
        "estimated_manual_minutes": manual_minutes,
        "estimated_automated_minutes": round(automated_minutes, 1),
        "estimated_time_saved_pct": round(time_saved_pct, 4),
        "avg_vendor_match_score": round(sum(i['vendor_match_score'] for i in invoices) / total, 3),
    }
    with open('data/automation_metrics.json', 'w') as f:
        json.dump(metrics, f, indent=2)

    with open('logs/run_log.json', 'w') as f:
        json.dump(run_log, f, indent=2)

    print(f"\n=== Automation Impact ===")
    print(json.dumps(metrics, indent=2))

    return invoices, metrics


if __name__ == '__main__':
    run_workflow()
