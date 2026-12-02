"""Export the Stock Transfer SAP integration as a credential-free JSON bundle."""
import ast
import json
from pathlib import Path


root = Path(__file__).resolve().parent
source = (root / 'stock_transfer.py').read_text(encoding='utf-8-sig')
tree = ast.parse(source)
lines = source.splitlines(keepends=True)
for node in reversed(tree.body):
    if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'DSN' for t in node.targets):
        lines[node.lineno - 1:node.end_lineno] = ['DSN = "DRIVER={HDBODBC};SERVERNODE=<SAP_HOST:PORT>;UID=<SAP_USER>;PWD=<SAP_PASSWORD>;"\n']
sanitized = ''.join(lines)
functions = []
for node in tree.body:
    if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
        sql = []
        for child in ast.walk(node):
            if isinstance(child, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'sql' for t in child.targets):
                sql.append(ast.get_source_segment(source, child.value))
        functions.append({'name': node.name, 'sourceLine': node.lineno,
                          'code': ast.get_source_segment(source, node), 'sqlTemplates': sql})
paths = ['src/components/StockTransfer.jsx', 'src/components/StockTransferWorkflow.jsx',
         'audit_stock_transfer_finished.py', 'run_stock_transfer_once.cmd',
         'run_stock_transfer_once_scheduled.cmd', 'requirements-stock-transfer.txt']
files = [{'path': 'stock_transfer.py', 'code': sanitized}]
files.extend({'path': p, 'code': (root / p).read_text(encoding='utf-8-sig')} for p in paths if (root / p).exists())
fields = ['Sales Order Display', 'SO Is PGI', 'SO PGI Post Date', 'Last Invoice Number',
          'Last Invoice Date', 'Invoice-to Name', 'Invoice BP Last Changed By',
          'Invoice BP Last Change Date', 'Company Stock Current Location']
bundle = {
    'scope': 'Stock Control / Stock Transfer page SAP integration',
    'site': 'https://schedule-final-tyn6.onrender.com/',
    'credentials': 'SAP DSN redacted. Firebase service account file excluded.',
    'flow': ['StockTransfer.jsx creates stock_transfer ticket with sapSyncStatus=pending',
             'stock_transfer.py selects records and reads SAP HANA',
             'SAP results are written to stock_transfer/{ticketId}',
             'StockTransfer.jsx and StockTransferWorkflow.jsx read these fields from Firebase'],
    'pageSapFields': fields,
    'relatedFirebasePaths': ['stock_transfer', 'stock_transfer_abnormal', 'sap_sync_locks/stock_transfer_worker', 'email_jobs'],
    'files': files,
    'pythonFunctionIndex': functions,
    'limitations': ['Frontend source files include surrounding non-SAP UI and workflow logic for context.',
                    'Schedule model and Regent Production are upstream schedule data; its external SAP importer is not established by this bundle.',
                    'audit_stock_transfer_finished.py is a read-only preliminary audit, not the production Finished rule.',
                    'Existing PGI query is sales-order-level; chassis/item-level Finished classification requires further validation.']
}
output = root / 'stock-transfer-sap-complete.json'
output.write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding='utf-8')
json.loads(output.read_text(encoding='utf-8'))
print(f'{output}\nFiles: {len(files)}; functions/classes: {len(functions)}; JSON valid')
