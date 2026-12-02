"""Read-only candidate audit; never updates Firebase or queues emails."""
import json
from pathlib import Path
import stock_transfer as st


def main():
    st.initialize_firebase()
    raw = st.db.reference('/stock_transfer').get() or {}
    candidates = {k: v for k, v in raw.items() if isinstance(v, dict)
                  and v.get('Company Stock Current Location') == 'Not in company warehouse'
                  and not v.get('deletedAt') and not v.get('cancelledAt')}
    print('Active candidate tickets:', len(candidates), flush=True)
    chassis = sorted({st.normalize_chassis(v.get('chassis')) for v in candidates.values()} - {''})
    orders = st.fetch_sales_orders_by_chassis(chassis)
    ids = orders['Sales Order SAP'].dropna().unique().tolist()
    pgi = st.fetch_last_valid_pgi_unreversed(ids)
    valid = set(pgi['Sales Order SAP'])
    rejected = set()
    for batch in st.chunk_list(ids):
        rows = st.hana_query(f'''SELECT "VBELN", "POSNR", "ABGRU" FROM "SAPHANADB"."VBAP"
            WHERE "MANDT" = '{st.MANDT}' AND "VBELN" IN ({st.sql_quote_list(batch)})
            AND COALESCE(TRIM("ABGRU"), '') <> '' ''')
        rejected.update((str(r['VBELN']).strip(), str(r['POSNR']).strip()) for _, r in rows.iterrows())
    report = []
    for key, ticket in candidates.items():
        ch = st.normalize_chassis(ticket.get('chassis'))
        matches = orders[orders['Chassis'] == ch]
        evidence = []
        for _, row in matches.iterrows():
            so = row['Sales Order SAP']
            evidence.append({'salesOrder': so, 'item': row['Sales Order Item'],
                             'unreversedPgiAtOrderLevel': so in valid,
                             'itemRejected': (so, row['Sales Order Item']) in rejected})
        report.append({'ticketId': key, 'chassis': ch, 'orders': evidence,
                       'preliminaryCandidate': len(evidence) == 1 and evidence[0]['unreversedPgiAtOrderLevel']
                       and not evidence[0]['itemRejected']})
    summary = {'tickets': len(report), 'uniqueChassis': len(chassis),
               'preliminaryCandidates': sum(r['preliminaryCandidate'] for r in report),
               'multipleOrders': sum(len(r['orders']) > 1 for r in report),
               'noOrder': sum(not r['orders'] for r in report)}
    output = Path('stock-transfer-finished-audit.json')
    output.write_text(json.dumps({'summary': summary, 'records': report}, indent=2), encoding='utf-8')
    print(json.dumps(summary), flush=True)
    print('Report:', output.resolve())


if __name__ == '__main__':
    main()
