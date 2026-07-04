"""
Mock ERP/Vendor Portal API
Author: Lavanya Kunche

Simulates the kind of internal REST APIs a finance automation workflow would
integrate with in a real company: a vendor invoice feed, a purchase-order
system of record, and a vendor master. The orchestrator (workflow_orchestrator.py)
consumes these endpoints exactly as it would a real ERP/AP system's API.
"""

from flask import Flask, jsonify, request
import pandas as pd

app = Flask(__name__)

vendor_master = pd.read_csv('data/vendor_master.csv').to_dict('records')
purchase_orders = pd.read_csv('data/purchase_orders.csv').to_dict('records')
invoices = pd.read_json('data/incoming_invoices.json').fillna('').to_dict('records')


@app.route('/api/v1/vendor-master', methods=['GET'])
def get_vendor_master():
    return jsonify({"count": len(vendor_master), "data": vendor_master})


@app.route('/api/v1/purchase-orders', methods=['GET'])
def get_purchase_orders():
    department = request.args.get('department')
    data = purchase_orders
    if department:
        data = [p for p in data if p['department'] == department]
    return jsonify({"count": len(data), "data": data})


@app.route('/api/v1/invoices/pending', methods=['GET'])
def get_pending_invoices():
    limit = request.args.get('limit', type=int)
    data = invoices[:limit] if limit else invoices
    return jsonify({"count": len(data), "data": data})


@app.route('/api/v1/health', methods=['GET'])
def health():
    return jsonify({"status": "ok", "service": "mock-erp-api"})


if __name__ == '__main__':
    app.run(port=5055)
