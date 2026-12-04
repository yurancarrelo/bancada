"""Sample data, catalogue page and command line."""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from bancada import catalog, db, seed
from bancada.__main__ import main
from bancada.table import format_euros, format_table
from tests.helpers import DatabaseTestCase


class SeedTests(DatabaseTestCase):

    def dump(self, conn):
        return "\n".join(conn.iterdump())

    def test_sample_data_is_deterministic(self):
        seed.populate(self.conn)
        other = db.connect(":memory:")
        db.create(other)
        seed.populate(other)
        self.assertEqual(self.dump(self.conn), self.dump(other))
        other.close()

    def test_sample_data_covers_the_whole_life_cycle(self):
        seed.populate(self.conn)
        count = lambda sql: self.conn.execute(sql).fetchone()[0]
        self.assertEqual(count("SELECT COUNT(*) FROM unidade"), seed.UNIT_COUNT)
        self.assertGreater(count("SELECT COUNT(*) FROM v_stock_disponivel"), 0)
        self.assertGreater(count("SELECT COUNT(*) FROM garantia"), 0)
        self.assertGreater(
            count("SELECT COUNT(*) FROM unidade WHERE estado IN ('diagnostico', 'reparacao')"), 0)
        self.assertEqual(self.conn.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_sample_customers_are_obviously_fake(self):
        seed.populate(self.conn)
        for row in self.conn.execute("SELECT nome, email FROM cliente"):
            self.assertTrue(row["nome"].startswith("Cliente Demo"))
            self.assertTrue(row["email"].endswith("@exemplo.invalid"))


class CatalogTests(DatabaseTestCase):

    def test_lists_units_for_sale_with_grade_price_and_warranty(self):
        self.unit_for_sale(price_cent=123400, grade="B", model="Modelo À Venda")
        page = catalog.build(self.conn)
        self.assertIn("Modelo À Venda", page)
        self.assertIn("BNC-0001", page)
        self.assertIn("1&nbsp;234,00&nbsp;€", page)
        self.assertIn('data-grau="B"', page)
        self.assertIn("Bom estado", page)
        self.assertIn("garantia 24 meses", page)

    def test_leaves_out_units_not_for_sale(self):
        self.new_unit(model="Modelo Na Bancada")
        sold = self.unit_for_sale(model="Modelo Vendido")
        self.sell(sold)
        page = catalog.build(self.conn)
        self.assertNotIn("Modelo Na Bancada", page)
        self.assertNotIn("Modelo Vendido", page)
        self.assertIn("não há unidades à venda", page)

    def test_says_it_is_a_demo_with_fictional_data(self):
        page = catalog.build(self.conn)
        self.assertIn("Isto é uma demonstração", page)
        self.assertIn("fictícios", page)
        self.assertIn("não se vende nada", page)

    def test_is_self_contained(self):
        self.unit_for_sale()
        page = catalog.build(self.conn)
        self.assertTrue(page.startswith("<!DOCTYPE html>"))
        self.assertIn('<html lang="pt-PT">', page)
        self.assertIn("prefers-color-scheme: dark", page)
        # The only absolute URLs are the link to the repository and the SVG
        # namespace: no CDN, no external fonts, images or scripts.
        for marker in ("<link", "<img", "src=", "@import", "url(http", "url(//"):
            self.assertNotIn(marker, page)

    def test_escapes_text_from_the_database(self):
        self.unit_for_sale(model="<script>alert(1)</script>")
        page = catalog.build(self.conn)
        self.assertNotIn("<script>alert(1)</script>", page)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", page)


class TableTests(unittest.TestCase):

    def test_formats_money_the_portuguese_way(self):
        self.assertEqual(format_euros(123456), "1 234,56 €")
        self.assertEqual(format_euros(900), "9,00 €")

    def test_aligns_columns_and_formats_cents_and_nulls(self):
        text = format_table(["nome", "preco_cent", "n"], [("a", 1000, 7), ("bcd", None, 12)])
        self.assertEqual(text.splitlines(), [
            "nome  preco_cent   n",
            "----  ----------  --",
            "a     10,00 €      7",
            "bcd   -           12",
            "(2 linhas)",
        ])


class CommandLineTests(unittest.TestCase):
    """Drive the CLI end to end on a database file in a temporary folder."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.database = str(self.folder / "teste.db")

    def run_cli(self, *arguments):
        """Return (exit code, stdout, stderr) of one CLI call."""
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(["--bd", self.database, *arguments])
        return code, out.getvalue(), err.getvalue()

    def test_full_journey_of_one_unit(self):
        steps = [
            ("criar",),
            ("entrada", "Lontra", "L5", "telemovel", "SN-1", "--gb", "64",
             "--custo", "80", "--data", "2026-03-01"),
            ("avancar", "1", "diagnostico", "--nota", "Não carrega", "--data", "2026-03-02"),
            ("avancar", "1", "reparacao", "--nota", "Porta de carga limpa",
             "--mao-obra", "15,50", "--data", "2026-03-03"),
            ("avancar", "1", "classificada", "--grau", "B", "--data", "2026-03-04"),
            ("avancar", "1", "a_venda", "--preco", "189,90", "--data", "2026-03-04"),
        ]
        for step in steps:
            code, _, err = self.run_cli(*step)
            self.assertEqual((code, err), (0, ""), step)

        page = self.folder / "site" / "index.html"
        self.assertEqual(self.run_cli("catalogo", "--saida", str(page))[0], 0)
        self.assertIn("189,90", page.read_text(encoding="utf-8"))

        code, out, _ = self.run_cli("consulta", "1")
        self.assertEqual(code, 0)
        self.assertIn("BNC-0001", out)
        self.assertIn("189,90 €", out)

        code, out, _ = self.run_cli("vender", "1", "--cliente", "Cliente Teste",
                                    "--email", "teste@exemplo.invalid",
                                    "--data", "2026-03-10")
        self.assertEqual(code, 0)
        code, out, _ = self.run_cli("consulta", "2")
        self.assertRegex(out, r"vendida\s+1")

    def test_refusals_are_reported_without_a_traceback(self):
        self.run_cli("criar")
        self.run_cli("entrada", "Lontra", "L5", "telemovel", "SN-1", "--custo", "80",
                     "--data", "2026-03-01")
        code, _, err = self.run_cli("avancar", "1", "a_venda", "--preco", "100",
                                    "--data", "2026-03-02")
        self.assertEqual(code, 1)
        self.assertIn("Recusado pela base de dados", err)
        self.assertIn("transição de estado não permitida", err)

    def test_create_with_sample_data_and_run_every_query(self):
        code, out, _ = self.run_cli("criar", "--exemplo")
        self.assertEqual(code, 0)
        self.assertIn(f"{seed.UNIT_COUNT} unidades", out)
        code, listing, _ = self.run_cli("consulta")
        numbers = [line.split()[0] for line in listing.splitlines()]
        self.assertGreaterEqual(len(numbers), 8)
        for number in numbers:
            code, out, err = self.run_cli("consulta", number)
            self.assertEqual((code, err), (0, ""), number)
            self.assertNotIn("(0 linhas)", out, number)

    def test_does_not_overwrite_an_existing_database(self):
        self.run_cli("criar")
        code, _, err = self.run_cli("criar")
        self.assertEqual(code, 1)
        self.assertIn("já existe", err)
