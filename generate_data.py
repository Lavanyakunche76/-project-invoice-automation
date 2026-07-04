import pandas as pd
import numpy as np
import json

np.random.seed(11)

# ---------------- Vendor Master (system of record) ----------------
vendor_master = [
    {"vendor_id": "V1001", "vendor_name": "Alpha Supplies Ltd", "gstin": "27ALPHA1234A1Z5", "payment_terms_days": 30},
    {"vendor_id": "V1002", "vendor_name": "Bright Logistics Pvt Ltd", "gstin": "07BRGHT5678B1Z2", "payment_terms_days": 45},
    {"vendor_id": "V1003", "vendor_name": "Cognizant Business Services", "gstin": "29COGNZ9012C1Z8", "payment_terms_days": 60},
    {"vendor_id": "V1004", "vendor_name": "Deccan Traders", "gstin": "36DECCN3456D1Z1", "payment_terms_days": 30},
    {"vendor_id": "V1005", "vendor_name": "Everest Consulting Group", "gstin": "06EVRST7890E1Z4", "payment_terms_days": 45},
    {"vendor_id": "V1006", "vendor_name": "Falcon IT Solutions", "gstin": "19FALCN2345F1Z7", "payment_terms_days": 30},
    {"vendor_id": "V1007", "vendor_name": "Global Print Co", "gstin": "24GLBPR6789G1Z3", "payment_terms_days": 15},
    {"vendor_id": "V1008", "vendor_name": "Horizon Facilities Management", "gstin": "33HRZON0123H1Z6", "payment_terms_days": 30},
]
pd.DataFrame(vendor_master).to_csv('data/vendor_master.csv', index=False)

# ---------------- Purchase Orders (system of record) ----------------
po_rows = []
po_id = 700000
for _ in range(500):
    po_id += 1
    vendor = np.random.choice(vendor_master)
    qty = np.random.randint(1, 50)
    unit_price = round(np.random.uniform(500, 25000), 2)
    po_rows.append({
        "po_number": f"PO-{po_id}",
        "vendor_id": vendor["vendor_id"],
        "vendor_name": vendor["vendor_name"],
        "po_date": pd.Timestamp('2026-01-01') + pd.Timedelta(days=int(np.random.randint(0, 150))),
        "quantity": qty,
        "unit_price": unit_price,
        "po_amount": round(qty * unit_price, 2),
        "department": np.random.choice(['Finance', 'Procurement', 'IT', 'Marketing', 'Operations']),
    })
po_df = pd.DataFrame(po_rows)
po_df['po_date'] = po_df['po_date'].dt.strftime('%Y-%m-%d')
po_df.to_csv('data/purchase_orders.csv', index=False)

# ---------------- Incoming Invoices (raw, as if pulled from vendor portal API) ----------------
# Simulates messy real-world data: name variants, rounding differences, missing PO refs, qty mismatches
name_variants = {
    "Alpha Supplies Ltd": ["Alpha Supplies Ltd", "Alpha Supplies Limited", "ALPHA SUPPLIES LTD."],
    "Bright Logistics Pvt Ltd": ["Bright Logistics Pvt Ltd", "Bright Logistics Private Limited", "Bright Logistics"],
    "Cognizant Business Services": ["Cognizant Business Services", "Cognizant Business Svcs", "Cognizant Biz Services"],
    "Deccan Traders": ["Deccan Traders", "Deccan Trading Co", "DECCAN TRADERS"],
    "Everest Consulting Group": ["Everest Consulting Group", "Everest Consulting", "Everest Consultants Grp"],
    "Falcon IT Solutions": ["Falcon IT Solutions", "Falcon Information Technology Solutions", "Falcon IT Soln"],
    "Global Print Co": ["Global Print Co", "Global Printing Company", "Global Print Co."],
    "Horizon Facilities Management": ["Horizon Facilities Management", "Horizon FM", "Horizon Facilities Mgmt"],
}

invoices = []
inv_id = 900000
sampled_pos = po_df.sample(420, random_state=3).to_dict('records')

for po in sampled_pos:
    inv_id += 1
    vendor_name_canonical = po['vendor_name']
    invoice_vendor_name = np.random.choice(name_variants[vendor_name_canonical])

    qty = po['quantity']
    amount = po['po_amount']
    po_ref = po['po_number']

    r = np.random.random()
    if r < 0.08:
        qty = qty - np.random.randint(1, 3)  # partial delivery / qty mismatch
        amount = round(qty * po['unit_price'], 2)
    elif r < 0.14:
        amount = round(amount * np.random.uniform(1.01, 1.05), 2)  # price/amount mismatch
    elif r < 0.19:
        po_ref = ""  # missing PO reference entirely
    elif r < 0.23:
        po_ref = po['po_number'] + "X"  # malformed PO ref (typo in vendor portal entry)

    invoice_date = pd.Timestamp(po['po_date']) + pd.Timedelta(days=int(np.random.randint(2, 20)))

    invoices.append({
        "invoice_id": f"INV-{inv_id}",
        "invoice_vendor_name": invoice_vendor_name,
        "invoice_date": invoice_date.strftime('%Y-%m-%d'),
        "po_reference": po_ref,
        "quantity_billed": qty,
        "invoice_amount": amount,
        "department": po['department'],
    })

# add some invoices with no matching PO at all (rogue/unauthorized spend)
for _ in range(15):
    inv_id += 1
    vendor = np.random.choice(vendor_master)
    invoices.append({
        "invoice_id": f"INV-{inv_id}",
        "invoice_vendor_name": np.random.choice(name_variants[vendor["vendor_name"]]),
        "invoice_date": (pd.Timestamp('2026-01-01') + pd.Timedelta(days=int(np.random.randint(0, 150)))).strftime('%Y-%m-%d'),
        "po_reference": "",
        "quantity_billed": np.random.randint(1, 20),
        "invoice_amount": round(np.random.uniform(5000, 80000), 2),
        "department": np.random.choice(['Finance', 'Procurement', 'IT', 'Marketing', 'Operations']),
    })

inv_df = pd.DataFrame(invoices).sample(frac=1, random_state=5).reset_index(drop=True)
inv_df.to_json('data/incoming_invoices.json', orient='records', indent=2)
inv_df.to_csv('data/incoming_invoices.csv', index=False)

print(f"Vendors: {len(vendor_master)} | POs: {len(po_df)} | Invoices: {len(inv_df)}")
