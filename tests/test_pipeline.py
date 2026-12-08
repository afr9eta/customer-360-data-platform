import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from src.pipeline import build, ROOT


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.out = Path(self.temp.name)
        self.metrics = build(ROOT / 'data/raw', self.out)
        self.conn = sqlite3.connect(self.out / 'customer360.sqlite')
        self.addCleanup(self.conn.close)

    def test_customer_grain(self):
        self.assertEqual(self.conn.execute('SELECT COUNT(*), COUNT(DISTINCT customer_id) FROM customer_360').fetchone(), (60, 60))

    def test_reconciliation(self):
        sales = self.conn.execute("SELECT SUM(amount_cents) FROM orders WHERE status='completed'").fetchone()[0]
        paid = self.conn.execute("SELECT SUM(amount_cents) FROM transactions WHERE status='paid'").fetchone()[0]
        self.assertEqual(self.metrics['sales_cents'], sales)
        self.assertEqual(self.metrics['paid_cents'], paid)

    def test_quality_and_referential_integrity(self):
        quality = json.loads((self.out / 'quality.json').read_text())
        self.assertEqual({k: v['rejected'] for k, v in quality.items()}, {'customers': 2, 'orders': 3, 'transactions': 2, 'support': 1})
        for stats in quality.values():
            self.assertEqual(stats['source'], stats['accepted'] + stats['rejected'])
        self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM orders o LEFT JOIN customers c USING(customer_id) WHERE c.customer_id IS NULL').fetchone()[0], 0)

    def test_idempotence(self):
        self.assertEqual(build(ROOT / 'data/raw', self.out), self.metrics)

    def test_support_no_fanout(self):
        self.assertEqual(self.conn.execute('SELECT SUM(tickets) FROM customer_360').fetchone()[0], self.conn.execute('SELECT COUNT(*) FROM support').fetchone()[0])


if __name__ == '__main__':
    unittest.main()
