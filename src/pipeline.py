"""Load the four source feeds and publish one row per customer."""
from contextlib import closing
import argparse
import csv
import datetime as dt
import html
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = {
    'customers': ('customer_id', 'name', 'email', 'region', 'created_at'),
    'orders': ('order_id', 'customer_id', 'order_date', 'status', 'amount_cents'),
    'transactions': ('transaction_id', 'order_id', 'transaction_date', 'status', 'amount_cents'),
    'support': ('ticket_id', 'customer_id', 'opened_at', 'status', 'category'),
}
STATUS = {'orders': {'completed', 'cancelled', 'pending'},
          'transactions': {'paid', 'pending', 'failed'}, 'support': {'open', 'closed'}}
DATE_FIELDS = {'customers': 'created_at', 'orders': 'order_date',
               'transactions': 'transaction_date', 'support': 'opened_at'}
FK = {'orders': ('customer_id', 'customers'), 'transactions': ('order_id', 'orders'),
      'support': ('customer_id', 'customers')}


def clean(table, row, known):
    values = {k: (row.get(k) or '').strip() for k in SCHEMAS[table]}
    for key in values:
        if key.endswith('_id'):
            values[key] = values[key].upper()
    if not all(values.values()):
        raise ValueError('missing field')
    values[DATE_FIELDS[table]] = dt.date.fromisoformat(values[DATE_FIELDS[table]]).isoformat()
    if table == 'customers':
        values['email'] = values['email'].lower()
        if '@' not in values['email'] or not all(values['email'].split('@', 1)):
            raise ValueError('invalid email')
    if table in STATUS:
        values['status'] = values['status'].lower()
        if values['status'] not in STATUS[table]:
            raise ValueError('invalid status')
    if 'amount_cents' in values:
        values['amount_cents'] = int(values['amount_cents'])
        if values['amount_cents'] < 0:
            raise ValueError('negative amount')
    if table in FK:
        key, parent = FK[table]
        if values[key] not in known[parent]:
            raise ValueError('unknown ' + key)
    return values


def export_csv(conn, sql, path):
    cursor = conn.execute(sql)
    with path.open('w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow([c[0] for c in cursor.description])
        writer.writerows(cursor)


def build(raw, out):
    out.mkdir(parents=True, exist_ok=True)
    db = out / 'customer360.sqlite'
    known, quality, rejected = {}, {}, []
    with closing(sqlite3.connect(db)) as conn, conn:
        # Rebuild all layers in a transaction; rerunning a snapshot is idempotent.
        conn.execute('BEGIN')
        for table in ['customer_360', *SCHEMAS]:
            conn.execute(f'DROP TABLE IF EXISTS {table}')
        for table, fields in SCHEMAS.items():
            columns = ', '.join(f'{k} ' + ('INTEGER' if k == 'amount_cents' else 'TEXT') + (' PRIMARY KEY' if i == 0 else '') for i,k in enumerate(fields))
            conn.execute(f'CREATE TABLE {table} ({columns})')
            known[table] = set()
            stats = {'source': 0, 'accepted': 0, 'rejected': 0}
            with (raw / f'{table}.csv').open(newline='', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                if not set(fields).issubset(reader.fieldnames or []):
                    raise ValueError(f'Missing columns in {table}')
                for line, row in enumerate(reader, 2):
                    stats['source'] += 1
                    try:
                        v = clean(table, row, known)
                        pk = v[fields[0]]
                        if pk in known[table]:
                            raise ValueError('duplicate primary key')
                    except (ValueError, TypeError) as exc:
                        stats['rejected'] += 1
                        rejected.append((table, line, str(exc)))
                        continue
                    conn.execute(f'INSERT INTO {table} VALUES ({",".join("?" for _ in fields)})', tuple(v[k] for k in fields))
                    known[table].add(pk)
                    stats['accepted'] += 1
            quality[table] = stats
        conn.execute((ROOT / 'sql/customer_360.sql').read_text())
        export_csv(conn, 'SELECT * FROM customer_360 ORDER BY customer_id', out / 'customer_360.csv')
        export_csv(conn, 'SELECT segment, COUNT(*) AS customers, SUM(sales_cents) AS sales_cents FROM customer_360 GROUP BY segment ORDER BY segment', out / 'segments.csv')
        count, buyers, sales, paid, tickets = conn.execute('SELECT COUNT(*), COALESCE(SUM(completed_orders > 0),0), COALESCE(SUM(sales_cents),0), COALESCE(SUM(paid_cents),0), COALESCE(SUM(open_tickets),0) FROM customer_360').fetchone()
    metrics = {'customers': count, 'buyers': buyers, 'sales_cents': sales, 'paid_cents': paid, 'open_tickets': tickets}
    (out / 'quality.json').write_text(json.dumps(quality, indent=2) + '\n')
    (out / 'metrics.json').write_text(json.dumps(metrics, indent=2) + '\n')
    with (out / 'rejected.csv').open('w', newline='') as f:
        w = csv.writer(f); w.writerow(['source', 'line', 'reason']); w.writerows(rejected)
    report(metrics, quality, out)
    return metrics


def report(metrics, quality, out):
    cards = [('Customers', metrics['customers']), ('Customers with purchases', metrics['buyers']),
             ('Completed sales', f"${metrics['sales_cents']/100:,.2f}"),
             ('Payments received', f"${metrics['paid_cents']/100:,.2f}"), ('Open tickets', metrics['open_tickets'])]
    blocks = ''.join(f'<article><small>{html.escape(k)}</small><strong>{v}</strong></article>' for k,v in cards)
    rows = ''.join(f'<tr><td>{k}</td><td>{v["source"]}</td><td>{v["accepted"]}</td><td>{v["rejected"]}</td></tr>' for k,v in quality.items())
    with (out / 'segments.csv').open() as f:
        segments = list(csv.DictReader(f))
    bars = ''.join(f'<div class="segment"><span>{html.escape(s["segment"])} · {s["customers"]}</span><meter min="0" max="{max(metrics["customers"],1)}" value="{s["customers"]}"></meter></div>' for s in segments)
    (out / 'dashboard.html').write_text(f'''<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Customer 360</title><style>
    *{{box-sizing:border-box}}body{{margin:0;background:#f3f6fa;color:#1c293a;font:16px system-ui,sans-serif}}main{{max-width:1100px;margin:auto;padding:40px 24px}}header{{border-bottom:1px solid #cbd5e1;margin-bottom:24px}}h1{{font-size:36px;margin:0}}p,small{{color:#526479}}section{{display:grid;grid-template-columns:repeat(auto-fit,minmax(165px,1fr));gap:14px}}article,.panel{{background:white;border:1px solid #dce4ee;border-radius:12px;padding:20px}}strong{{display:block;font-size:25px;margin-top:10px}}.panel{{margin-top:24px}}table{{border-collapse:collapse;width:100%}}td,th{{text-align:left;border-bottom:1px solid #e3e9ef;padding:12px}}.segment{{display:grid;grid-template-columns:160px 1fr;align-items:center;gap:14px;margin:12px 0}}meter{{width:100%;height:24px;accent-color:#137b88}}footer{{margin-top:24px;color:#526479;font-size:13px}}</style></head><body><main><header><h1>Customer 360</h1><p>Sales, payments and support · Synthetic snapshot</p></header><section>{blocks}</section><div class="panel"><h2>Customer segments</h2>{bars}</div><div class="panel"><h2>Source data quality</h2><table><thead><tr><th>Source</th><th>Rows</th><th>Accepted</th><th>Rejected</th></tr></thead><tbody>{rows}</tbody></table></div><footer>Amounts in USD. Sales reflect completed orders; payments reflect paid transactions. No real customer information.</footer></main></body></html>''', encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw', type=Path, default=ROOT / 'data/raw')
    parser.add_argument('--out', type=Path, default=ROOT / 'outputs')
    args = parser.parse_args()
    print(json.dumps(build(args.raw, args.out), indent=2))
