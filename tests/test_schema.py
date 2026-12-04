"""Every constraint and trigger gets a test that tries to break it."""

import unittest

from bancada import db
from tests.helpers import DatabaseTestCase


class ConstraintTests(DatabaseTestCase):
    """PRIMARY KEY, FOREIGN KEY, UNIQUE, CHECK and STRICT typing."""

    def test_foreign_keys_are_enforced(self):
        self.assert_refused(
            "FOREIGN KEY",
            "INSERT INTO unidade (modelo_id, numero_serie, cor, custo_aquisicao_cent,"
            " data_estado) VALUES (999, 'X', 'preto', 1, '2026-01-01')")

    def test_brand_name_is_unique(self):
        self.conn.execute("INSERT INTO marca (nome) VALUES ('Lontra')")
        self.assert_refused("UNIQUE", "INSERT INTO marca (nome) VALUES ('Lontra')")

    def test_model_is_unique_within_brand(self):
        self.new_unit()
        self.assert_refused(
            "UNIQUE",
            "INSERT INTO modelo (marca_id, nome, categoria)"
            " VALUES (1, 'Modelo Teste', 'tablet')")

    def test_model_category_must_be_known(self):
        self.new_unit()
        self.assert_refused(
            "CHECK",
            "INSERT INTO modelo (marca_id, nome, categoria) VALUES (1, 'X', 'frigorifico')")

    def test_serial_number_is_unique(self):
        self.new_unit()
        self.assert_refused(
            "UNIQUE",
            "INSERT INTO unidade (modelo_id, numero_serie, cor, custo_aquisicao_cent,"
            " data_estado) VALUES (1, 'SN-001', 'preto', 1, '2026-01-01')")

    def test_cost_cannot_be_negative(self):
        unit = self.new_unit()
        self.assert_refused(
            "CHECK", "UPDATE unidade SET custo_aquisicao_cent = -1 WHERE id = ?", (unit,))

    def test_storage_must_be_positive(self):
        unit = self.new_unit()
        self.assert_refused(
            "CHECK", "UPDATE unidade SET armazenamento_gb = 0 WHERE id = ?", (unit,))

    def test_price_must_be_positive(self):
        unit = self.new_unit()
        self.assert_refused(
            "CHECK", "UPDATE unidade SET preco_cent = 0 WHERE id = ?", (unit,))

    def test_date_must_be_a_real_iso_date(self):
        self.new_unit()
        for bad_date in ("2026-02-30", "01/02/2026", "ontem"):
            self.assert_refused(
                "CHECK",
                "INSERT INTO unidade (modelo_id, numero_serie, cor, custo_aquisicao_cent,"
                " data_estado) VALUES (1, 'SN-X', 'preto', 1, ?)", (bad_date,))

    def test_state_must_exist(self):
        unit = self.new_unit()
        self.conn.execute("DROP TRIGGER unidade_transicao_valida")
        self.assert_refused(
            "FOREIGN KEY",
            "UPDATE unidade SET estado = 'perdida', grau = 'A', preco_cent = 100"
            " WHERE id = ?", (unit,))

    def test_grade_must_exist(self):
        unit = self.new_unit()
        self.assert_refused(
            "FOREIGN KEY", "UPDATE unidade SET grau = 'D' WHERE id = ?", (unit,))
        self.assert_refused(
            "CHECK",
            "INSERT INTO grau (codigo, descricao, meses_garantia) VALUES ('D', 'x', 6)")

    def test_warranty_months_must_be_positive(self):
        self.assert_refused(
            "CHECK", "UPDATE grau SET meses_garantia = 0 WHERE codigo = 'A'")

    def test_classified_unit_needs_a_grade(self):
        unit = self.new_unit()
        db.advance(self.conn, unit, "diagnostico", "2026-01-02")
        with self.assertRaises(self.refusal) as caught:
            db.advance(self.conn, unit, "classificada", "2026-01-03")  # no grade
        self.assertIn("classificada_tem_grau", str(caught.exception))
        self.assertEqual(self.state_of(unit), "diagnostico")

    def test_unit_for_sale_needs_a_price(self):
        unit = self.new_unit()
        db.advance(self.conn, unit, "diagnostico", "2026-01-02")
        db.advance(self.conn, unit, "classificada", "2026-01-03", grade="B")
        with self.assertRaises(self.refusal) as caught:
            db.advance(self.conn, unit, "a_venda", "2026-01-04")  # no price
        self.assertIn("a_venda_tem_preco", str(caught.exception))
        self.assertEqual(self.state_of(unit), "classificada")

    def test_strict_tables_refuse_wrong_types(self):
        unit = self.new_unit()
        self.assert_refused(
            "cannot store TEXT",
            "UPDATE unidade SET custo_aquisicao_cent = 'muito' WHERE id = ?", (unit,))

    def test_intervention_type_must_be_known(self):
        unit = self.new_unit()
        self.assert_refused(
            "CHECK",
            "INSERT INTO intervencao (unidade_id, tipo, descricao, data_inicio)"
            " VALUES (?, 'pintura', 'x', '2026-01-01')", (unit,))

    def test_intervention_cannot_end_before_it_starts(self):
        unit = self.new_unit()
        self.assert_refused(
            "fim_depois_do_inicio",
            "INSERT INTO intervencao (unidade_id, tipo, descricao, data_inicio, data_fim)"
            " VALUES (?, 'diagnostico', 'x', '2026-01-05', '2026-01-04')", (unit,))

    def test_labour_cannot_be_negative(self):
        unit = self.new_unit()
        self.assert_refused(
            "CHECK",
            "INSERT INTO intervencao (unidade_id, tipo, descricao, data_inicio,"
            " mao_obra_cent) VALUES (?, 'reparacao', 'x', '2026-01-05', -5)", (unit,))

    def test_only_one_open_intervention_per_unit(self):
        unit = self.new_unit()
        db.advance(self.conn, unit, "diagnostico", "2026-01-02")
        self.assert_refused(
            "UNIQUE",
            "INSERT INTO intervencao (unidade_id, tipo, descricao, data_inicio)"
            " VALUES (?, 'reparacao', 'x', '2026-01-02')", (unit,))

    def test_part_reference_is_unique(self):
        db.add_part(self.conn, "BAT-1", "Bateria", 1000, 5)
        with self.assertRaises(self.refusal):
            db.add_part(self.conn, "BAT-1", "Outra bateria", 1000, 5)

    def test_part_cost_cannot_be_negative(self):
        self.assert_refused(
            "CHECK",
            "INSERT INTO peca (referencia, nome, custo_cent, stock) VALUES ('X', 'x', -1, 1)")

    def test_part_quantity_must_be_positive(self):
        unit = self.new_unit()
        db.add_part(self.conn, "BAT-1", "Bateria", 1000, 5)
        db.advance(self.conn, unit, "diagnostico", "2026-01-02")
        self.assert_refused(
            "CHECK",
            "INSERT INTO intervencao_peca (intervencao_id, peca_id, quantidade)"
            " VALUES (1, 1, 0)")

    def test_same_part_only_once_per_intervention(self):
        unit = self.new_unit()
        db.add_part(self.conn, "BAT-1", "Bateria", 1000, 5)
        db.advance(self.conn, unit, "diagnostico", "2026-01-02", parts=[("BAT-1", 1)])
        self.assert_refused(
            "UNIQUE",
            "INSERT INTO intervencao_peca (intervencao_id, peca_id, quantidade)"
            " VALUES (1, 1, 1)")

    def test_customer_email_is_unique_and_looks_like_an_email(self):
        self.conn.execute(
            "INSERT INTO cliente (nome, email) VALUES ('Cliente 1', 'a@exemplo.invalid')")
        self.assert_refused(
            "UNIQUE",
            "INSERT INTO cliente (nome, email) VALUES ('Cliente 2', 'a@exemplo.invalid')")
        self.assert_refused(
            "CHECK", "INSERT INTO cliente (nome, email) VALUES ('Cliente 3', 'sem-arroba')")

    def test_sale_needs_an_existing_customer_and_a_valid_date(self):
        self.assert_refused(
            "FOREIGN KEY", "INSERT INTO venda (cliente_id, data) VALUES (42, '2026-01-01')")
        self.conn.execute(
            "INSERT INTO cliente (nome, email) VALUES ('Cliente 1', 'a@exemplo.invalid')")
        self.assert_refused(
            "CHECK", "INSERT INTO venda (cliente_id, data) VALUES (1, 'amanha')")

    def test_sale_price_must_be_positive(self):
        unit = self.unit_for_sale(price_cent=5000)
        with self.assertRaises(self.refusal) as caught:
            self.sell(unit, discount_cent=5000)  # would be sold for 0
        self.assertIn("CHECK", str(caught.exception))
        self.assertEqual(self.state_of(unit), "a_venda")

    def test_primary_key_alone_stops_a_second_sale_line(self):
        # Second safety net: even without the trigger, the primary key of
        # linha_venda refuses to list the same unit twice.
        unit = self.unit_for_sale()
        self.sell(unit)
        self.conn.execute("DROP TRIGGER linha_venda_exige_unidade_a_venda")
        self.assert_refused(
            "UNIQUE",
            "INSERT INTO linha_venda (unidade_id, venda_id, preco_cent) VALUES (?, 1, 100)",
            (unit,))

    def test_warranty_needs_a_sale_and_must_end_after_it_starts(self):
        unit = self.unit_for_sale()
        self.assert_refused(
            "FOREIGN KEY",
            "INSERT INTO garantia (unidade_id, data_inicio, data_fim)"
            " VALUES (?, '2026-01-01', '2027-01-01')", (unit,))
        self.sell(unit)
        self.assert_refused(
            "CHECK", "UPDATE garantia SET data_fim = data_inicio WHERE unidade_id = ?",
            (unit,))

    def test_referenced_rows_cannot_be_deleted(self):
        unit = self.unit_for_sale()
        self.assert_refused("FOREIGN KEY", "DELETE FROM modelo")
        self.sell(unit)
        self.assert_refused("FOREIGN KEY", "DELETE FROM linha_venda")


class TriggerTests(DatabaseTestCase):
    """Rules that span several rows or tables."""

    def test_new_unit_must_start_in_entrada(self):
        self.new_unit()
        self.assert_refused(
            "começar no estado entrada",
            "INSERT INTO unidade (modelo_id, numero_serie, cor, custo_aquisicao_cent,"
            " estado, data_estado, grau, preco_cent)"
            " VALUES (1, 'SN-X', 'preto', 1, 'a_venda', '2026-01-01', 'A', 100)")

    def test_states_cannot_be_skipped(self):
        unit = self.new_unit()
        self.assert_refused(
            "transição de estado não permitida",
            "UPDATE unidade SET estado = 'reparacao' WHERE id = ?", (unit,))
        # For the later states other triggers may answer first; what matters
        # is that the database refuses and the unit stays where it was.
        for state in ("classificada", "a_venda", "vendida"):
            with self.assertRaises(self.refusal):
                self.conn.execute(
                    "UPDATE unidade SET estado = ?, grau = 'A', preco_cent = 100"
                    " WHERE id = ?", (state, unit))
        self.assertEqual(self.state_of(unit), "entrada")

    def test_states_cannot_go_back(self):
        unit = self.unit_for_sale()
        self.assert_refused(
            "transição de estado não permitida",
            "UPDATE unidade SET estado = 'diagnostico' WHERE id = ?", (unit,))

    def test_state_date_cannot_go_back(self):
        unit = self.new_unit(day="2026-03-10")
        with self.assertRaises(self.refusal) as caught:
            db.advance(self.conn, unit, "diagnostico", "2026-03-09")
        self.assertIn("anterior", str(caught.exception))

    def test_cannot_classify_without_a_finished_diagnostic(self):
        unit = self.new_unit()
        # Reach 'diagnostico' by hand, without recording the intervention.
        self.conn.execute("UPDATE unidade SET estado = 'diagnostico' WHERE id = ?", (unit,))
        self.assert_refused(
            "não tem um diagnóstico concluído",
            "UPDATE unidade SET estado = 'classificada', grau = 'A' WHERE id = ?", (unit,))

    def test_cannot_classify_with_work_still_open(self):
        unit = self.new_unit()
        db.advance(self.conn, unit, "diagnostico", "2026-01-02")
        db.advance(self.conn, unit, "reparacao", "2026-01-03")  # repair stays open
        self.assert_refused(
            "intervenção aberta",
            "UPDATE unidade SET estado = 'classificada', grau = 'A' WHERE id = ?", (unit,))

    def test_cannot_go_on_sale_without_diagnostic_and_grade(self):
        # The only road to 'a_venda' goes through 'classificada', and that
        # road is closed without a diagnostic and a grade.
        unit = self.new_unit()
        self.assert_refused(
            "transição de estado não permitida",
            "UPDATE unidade SET estado = 'a_venda', preco_cent = 100 WHERE id = ?", (unit,))
        db.advance(self.conn, unit, "diagnostico", "2026-01-02")
        self.assert_refused(
            "transição de estado não permitida",
            "UPDATE unidade SET estado = 'a_venda', preco_cent = 100 WHERE id = ?", (unit,))

    def test_cannot_mark_as_sold_without_a_sale(self):
        unit = self.unit_for_sale()
        self.assert_refused(
            "através de uma venda",
            "UPDATE unidade SET estado = 'vendida' WHERE id = ?", (unit,))

    def test_unit_cannot_be_sold_twice(self):
        unit = self.unit_for_sale()
        self.sell(unit)
        with self.assertRaises(self.refusal) as caught:
            self.sell(unit, day="2026-01-11", email="outro@exemplo.invalid")
        self.assertIn("não está à venda", str(caught.exception))
        lines = self.conn.execute("SELECT COUNT(*) FROM linha_venda").fetchone()[0]
        self.assertEqual(lines, 1)

    def test_unit_not_for_sale_cannot_be_sold(self):
        unit = self.new_unit()
        with self.assertRaises(self.refusal) as caught:
            self.sell(unit)
        self.assertIn("não está à venda", str(caught.exception))
        # The whole sale was rolled back, including its header.
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM venda").fetchone()[0], 0)

    def test_sale_marks_unit_as_sold_and_creates_warranty(self):
        unit = self.unit_for_sale(grade="B")  # grade B: 24 months
        self.sell(unit, day="2026-01-31")
        self.assertEqual(self.state_of(unit), "vendida")
        warranty = self.conn.execute(
            "SELECT data_inicio, data_fim FROM garantia WHERE unidade_id = ?", (unit,)
        ).fetchone()
        self.assertEqual(tuple(warranty), ("2026-01-31", "2028-01-31"))

    def test_history_records_every_state_change(self):
        unit = self.unit_for_sale(arrival="2026-01-01", on_sale="2026-01-05")
        self.sell(unit, day="2026-01-10")
        history = self.conn.execute(
            "SELECT estado_anterior, estado_novo, data FROM historico_estado"
            " WHERE unidade_id = ? ORDER BY id", (unit,)).fetchall()
        self.assertEqual([tuple(row) for row in history], [
            (None, "entrada", "2026-01-01"),
            ("entrada", "diagnostico", "2026-01-01"),
            ("diagnostico", "classificada", "2026-01-05"),
            ("classificada", "a_venda", "2026-01-05"),
            ("a_venda", "vendida", "2026-01-10"),
        ])

    def test_history_cannot_be_changed_or_deleted(self):
        self.new_unit()
        self.assert_refused(
            "não pode ser alterado", "UPDATE historico_estado SET data = '2020-01-01'")
        self.assert_refused("não pode ser apagado", "DELETE FROM historico_estado")

    def test_using_parts_reduces_stock(self):
        unit = self.new_unit()
        db.add_part(self.conn, "BAT-1", "Bateria", 1000, 5)
        db.advance(self.conn, unit, "diagnostico", "2026-01-02")
        db.advance(self.conn, unit, "reparacao", "2026-01-03", parts=[("BAT-1", 2)])
        stock = self.conn.execute("SELECT stock FROM peca").fetchone()[0]
        self.assertEqual(stock, 3)

    def test_cannot_use_more_parts_than_in_stock(self):
        unit = self.new_unit()
        db.add_part(self.conn, "BAT-1", "Bateria", 1000, 1)
        db.advance(self.conn, unit, "diagnostico", "2026-01-02")
        with self.assertRaises(self.refusal) as caught:
            db.advance(self.conn, unit, "reparacao", "2026-01-03", parts=[("BAT-1", 2)])
        self.assertIn("CHECK", str(caught.exception))
        # Rolled back: the unit did not move and the stock is intact.
        self.assertEqual(self.state_of(unit), "diagnostico")
        self.assertEqual(self.conn.execute("SELECT stock FROM peca").fetchone()[0], 1)


class IndexTests(DatabaseTestCase):

    def test_stock_lookup_uses_the_state_index(self):
        plan = self.conn.execute(
            "EXPLAIN QUERY PLAN SELECT id FROM unidade WHERE estado = 'a_venda'"
        ).fetchall()
        self.assertIn("idx_unidade_estado", plan[0]["detail"])


if __name__ == "__main__":
    unittest.main()
