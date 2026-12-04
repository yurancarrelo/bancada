"""Views must return the expected values for small, known data sets."""

from datetime import date, timedelta

from bancada import db
from tests.helpers import DatabaseTestCase


class ViewTests(DatabaseTestCase):

    def rows(self, sql):
        return [tuple(row) for row in self.conn.execute(sql)]

    def test_stock_lists_only_units_for_sale(self):
        self.new_unit()                                  # still at 'entrada'
        for_sale = self.unit_for_sale(price_cent=19900, grade="B")
        sold = self.unit_for_sale()
        self.sell(sold)
        self.assertEqual(
            self.rows("SELECT unidade_id, referencia, marca, modelo, categoria, grau,"
                      " preco_cent, meses_garantia FROM v_stock_disponivel"),
            [(for_sale, "BNC-0002", "Marca Teste", "Modelo Teste", "telemovel", "B",
              19900, 24)])

    def test_cost_adds_purchase_labour_and_parts(self):
        db.add_part(self.conn, "ECR-1", "Ecrã", 3000, 10)
        db.add_part(self.conn, "BAT-1", "Bateria", 1000, 10)
        unit = self.new_unit(cost_cent=10000)
        db.advance(self.conn, unit, "diagnostico", "2026-01-02", labour_cent=500)
        db.advance(self.conn, unit, "reparacao", "2026-01-03", labour_cent=2000,
                   parts=[("ECR-1", 1), ("BAT-1", 2)])
        untouched = self.new_unit(cost_cent=7000)
        self.assertEqual(
            self.rows("SELECT * FROM v_custo_unidade ORDER BY unidade_id"),
            # labour 500 + 2000 (not multiplied by the two parts); parts 3000 + 2 * 1000
            [(unit, 10000, 2500, 5000), (untouched, 7000, 0, 0)])

    def test_margin_is_price_paid_minus_total_cost(self):
        db.add_part(self.conn, "BAT-1", "Bateria", 1000, 10)
        unit = self.new_unit(cost_cent=10000)
        db.advance(self.conn, unit, "diagnostico", "2026-01-02")
        db.advance(self.conn, unit, "reparacao", "2026-01-03", labour_cent=2000,
                   parts=[("BAT-1", 1)])
        db.advance(self.conn, unit, "classificada", "2026-01-04", grade="A")
        db.advance(self.conn, unit, "a_venda", "2026-01-04", price_cent=21000)
        self.unit_for_sale()                             # not sold: not in the view
        sale = self.sell(unit, discount_cent=1000)       # paid 20000
        self.assertEqual(
            self.rows("SELECT * FROM v_margem_unidade"),
            [(unit, sale, 20000, 13000, 7000, 35.0)])

    def test_bench_time_counts_days_from_arrival_to_shelf(self):
        unit = self.unit_for_sale(arrival="2026-01-01", on_sale="2026-01-11")
        self.new_unit()                                  # never reached the shelf
        self.assertEqual(
            self.rows("SELECT * FROM v_tempo_bancada"),
            [(unit, "2026-01-01", "2026-01-11", 10)])

    def test_average_bench_time_per_category(self):
        self.unit_for_sale(arrival="2026-01-01", on_sale="2026-01-05")   # 4 days
        self.unit_for_sale(arrival="2026-01-01", on_sale="2026-01-10")   # 9 days
        self.unit_for_sale(arrival="2026-02-01", on_sale="2026-02-03",   # 2 days
                           category="portatil", model="Portátil Teste")
        self.assertEqual(
            self.rows("SELECT * FROM v_tempo_medio_bancada ORDER BY categoria"),
            [("portatil", 1, 2.0, 2), ("telemovel", 2, 6.5, 9)])

    def test_expiring_warranties_are_the_ones_ending_within_90_days(self):
        today = date.today()

        def sold_days_ago(days, grade, email):
            day = (today - timedelta(days=days)).isoformat()
            unit = self.unit_for_sale(grade=grade, arrival=day, on_sale=day)
            self.sell(unit, day=day, email=email)
            return unit

        # Grade C gives 18 months (about 548 days) of warranty.
        ending_soon = sold_days_ago(500, "C", "a@exemplo.invalid")
        sold_days_ago(700, "C", "b@exemplo.invalid")     # already expired
        sold_days_ago(10, "C", "c@exemplo.invalid")      # ends in about 18 months
        sold_days_ago(500, "A", "d@exemplo.invalid")     # 36 months: far away
        rows = self.rows("SELECT unidade_id, referencia, email, dias_restantes"
                         " FROM v_garantias_a_expirar")
        self.assertEqual(len(rows), 1)
        unit, reference, email, days_left = rows[0]
        self.assertEqual((unit, reference, email),
                         (ending_soon, f"BNC-{ending_soon:04d}", "a@exemplo.invalid"))
        self.assertTrue(0 <= days_left <= 90)
