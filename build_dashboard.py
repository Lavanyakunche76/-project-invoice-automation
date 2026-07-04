import json
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.chart import BarChart, PieChart, Reference
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

with open('data/reconciliation_results.json') as f:
    results = json.load(f)
with open('data/automation_metrics.json') as f:
    metrics = json.load(f)
with open('logs/run_log.json') as f:
    run_log = json.load(f)

df = pd.DataFrame(results)

wb = Workbook()
HEADER_FILL = PatternFill('solid', start_color='0B5345')
HEADER_FONT = Font(name='Arial', bold=True, color='FFFFFF', size=11)
TITLE_FONT = Font(name='Arial', bold=True, size=16, color='0B5345')

# ---------------- Sheet 1: Reconciliation Results ----------------
ws = wb.active
ws.title = 'Reconciliation Results'
cols = ['invoice_id', 'invoice_vendor_name', 'resolved_vendor_id', 'vendor_match_score',
        'invoice_date', 'po_reference', 'quantity_billed', 'invoice_amount',
        'department', 'match_status', 'disposition']
ws.append(cols)
for c in range(1, len(cols) + 1):
    cell = ws.cell(row=1, column=c)
    cell.font = HEADER_FONT
    cell.fill = HEADER_FILL

for row in df[cols].itertuples(index=False):
    ws.append(list(row))

for c in range(1, len(cols) + 1):
    ws.column_dimensions[get_column_letter(c)].width = 17
ws.freeze_panes = 'A2'
n_rows = len(df) + 1
tab = Table(displayName="Reconciliation", ref=f"A1:{get_column_letter(len(cols))}{n_rows}")
tab.tableStyleInfo = TableStyleInfo(name="TableStyleMedium7", showRowStripes=True)
ws.add_table(tab)

# ---------------- Sheet 2: Workflow Run Log ----------------
ws_log = wb.create_sheet('Workflow Run Log')
log_cols = ['step_id', 'description', 'status', 'detail', 'duration_sec', 'timestamp']
ws_log.append(log_cols)
for c in range(1, len(log_cols) + 1):
    cell = ws_log.cell(row=1, column=c)
    cell.font = HEADER_FONT
    cell.fill = HEADER_FILL
for entry in run_log:
    ws_log.append([entry[c] for c in log_cols])
for c in range(1, len(log_cols) + 1):
    ws_log.column_dimensions[get_column_letter(c)].width = 22

# ---------------- Sheet 3: Disposition & Department Summary ----------------
ws_s = wb.create_sheet('Summary')
ws_s['A1'] = 'Disposition Breakdown'
ws_s['A1'].font = Font(bold=True, size=12)
ws_s.append(['Disposition', 'Count'])
for c in range(1, 3):
    ws_s.cell(row=2, column=c).font = HEADER_FONT
    ws_s.cell(row=2, column=c).fill = HEADER_FILL
dispositions = df['disposition'].value_counts()
for i, (k, v) in enumerate(dispositions.items(), start=3):
    ws_s.cell(row=i, column=1, value=k)
    ws_s.cell(row=i, column=2, value=int(v))
disp_last = 2 + len(dispositions)

ws_s['D1'] = 'Needs Review — by Department'
ws_s['D1'].font = Font(bold=True, size=12)
ws_s.cell(row=2, column=4, value='Department')
ws_s.cell(row=2, column=5, value='Count')
for c in range(4, 6):
    ws_s.cell(row=2, column=c).font = HEADER_FONT
    ws_s.cell(row=2, column=c).fill = HEADER_FILL
review_by_dept = df[df['disposition'] == 'NEEDS_REVIEW']['department'].value_counts()
for i, (k, v) in enumerate(review_by_dept.items(), start=3):
    ws_s.cell(row=i, column=4, value=k)
    ws_s.cell(row=i, column=5, value=int(v))
dept_last = 2 + len(review_by_dept)

for c in range(1, 7):
    ws_s.column_dimensions[get_column_letter(c)].width = 20

# ---------------- Sheet 4: Dashboard ----------------
ws_dash = wb.create_sheet('Dashboard')
ws_dash.sheet_view.showGridLines = False
ws_dash['B2'] = 'Invoice-to-Payment Automation Dashboard'
ws_dash['B2'].font = TITLE_FONT
ws_dash['B3'] = 'Prepared by Lavanya Kunche | Data Analyst Portfolio Project'
ws_dash['B3'].font = Font(name='Arial', italic=True, size=10, color='808080')

kpis = [
    ('Total Invoices Processed', metrics['total_invoices'], '#,##0'),
    ('Straight-Through Rate', metrics['straight_through_processing_rate'], '0.0%'),
    ('Est. Time Saved', metrics['estimated_time_saved_pct'], '0.0%'),
    ('Avg Vendor Match Score', metrics['avg_vendor_match_score'], '0.0%'),
]
for i, (label, value, fmt) in enumerate(kpis):
    col = 2 + i * 2
    letter = get_column_letter(col)
    ws_dash.merge_cells(f'{letter}5:{get_column_letter(col+1)}5')
    c1 = ws_dash[f'{letter}5']
    c1.value = label
    c1.font = Font(name='Arial', size=10, color='FFFFFF', bold=True)
    c1.fill = PatternFill('solid', start_color='0E6655')
    c1.alignment = Alignment(horizontal='center')
    ws_dash.merge_cells(f'{letter}6:{get_column_letter(col+1)}6')
    c2 = ws_dash[f'{letter}6']
    c2.value = value
    c2.number_format = fmt
    c2.font = Font(name='Arial', size=14, bold=True, color='0B5345')
    c2.alignment = Alignment(horizontal='center')
    c2.fill = PatternFill('solid', start_color='D5F5E3')

ws_dash['B8'] = f"Manual estimate: {metrics['estimated_manual_minutes']:,} min  →  Automated: {metrics['estimated_automated_minutes']:,} min"
ws_dash['B8'].font = Font(italic=True, size=10, color='555555')

pie1 = PieChart()
pie1.title = 'Invoice Disposition'
pdata = Reference(ws_s, min_col=2, min_row=2, max_row=disp_last)
pcats = Reference(ws_s, min_col=1, min_row=3, max_row=disp_last)
pie1.add_data(pdata, titles_from_data=True)
pie1.set_categories(pcats)
pie1.height = 8
pie1.width = 12
ws_dash.add_chart(pie1, 'B10')

bar1 = BarChart()
bar1.title = 'Exceptions Needing Review — by Department'
data1 = Reference(ws_s, min_col=5, min_row=2, max_row=dept_last)
cats1 = Reference(ws_s, min_col=4, min_row=3, max_row=dept_last)
bar1.add_data(data1, titles_from_data=True)
bar1.set_categories(cats1)
bar1.height = 8
bar1.width = 14
ws_dash.add_chart(bar1, 'L10')

ws_dash.column_dimensions['A'].width = 2
for c in range(2, 22):
    ws_dash.column_dimensions[get_column_letter(c)].width = 11

wb.save('dashboard/Invoice_Automation_Dashboard.xlsx')
print('saved')
