"""Shared fixtures: an in-memory database and shortcuts to fill it."""

import unittest

from bancada import db


class DatabaseTestCase(unittest.TestCase):
    """Each test gets a fresh in-memory database with the schema loaded."""

    def setUp(self):
        self.conn = db.connect(":memory:")
        db.create(self.conn)
        self.serial = 0

    def tearDown(self):
        self.conn.close()

    def new_unit(self, day="2026-01-01", cost_cent=10000, category="telemovel",
                 model="Modelo Teste"):
        """Insert a unit in state 'entrada' and return its id."""
        self.serial += 1
        return db.add_unit(self.conn, "Marca Teste", model, category,
                           f"SN-{self.serial:03d}", "preto", cost_cent, day, 64)

    def unit_for_sale(self, price_cent=20000, grade="A", cost_cent=10000,
                      category="telemovel", model="Modelo Teste",
                      arrival="2026-01-01", on_sale="2026-01-05"):
        """Insert a unit and walk it through the bench until it is for sale."""
        unit = self.new_unit(arrival, cost_cent, category, model)
        db.advance(self.conn, unit, "diagnostico", arrival, note="teste")
        db.advance(self.conn, unit, "classificada", on_sale, grade=grade)
        db.advance(self.conn, unit, "a_venda", on_sale, price_cent=price_cent)
        return unit

    def sell(self, unit, day="2026-01-10", email="cliente@exemplo.invalid",
             discount_cent=0):
        return db.sell(self.conn, [unit], "Cliente Teste", email, day, discount_cent)

    def state_of(self, unit):
        row = self.conn.execute("SELECT estado FROM unidade WHERE id = ?", (unit,))
        return row.fetchone()["estado"]

    def assert_refused(self, message, sql, params=()):
        """The statement must be refused by the database with this message."""
        with self.assertRaises(self.refusal) as caught:
            self.conn.execute(sql, params)
        self.assertIn(message, str(caught.exception))

    # Constraint and trigger violations (and STRICT type errors) all surface
    # as subclasses of sqlite3.DatabaseError.
    refusal = db.sqlite3.DatabaseError
