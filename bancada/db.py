"""Thin layer over sqlite3: open the database and run the shop operations.

The business rules live in schema.sql (constraints and triggers). The
functions here only issue the SQL in the right order; when a rule is broken
SQLite raises sqlite3.IntegrityError and the transaction is rolled back.
"""

import sqlite3
from pathlib import Path

SCHEMA_FILE = Path(__file__).resolve().parent.parent / "schema.sql"

# States in which the unit is on the bench and has an open intervention.
BENCH_STATES = ("diagnostico", "reparacao")


def connect(path=":memory:"):
    """Open a connection with foreign keys enforced and rows usable as dicts."""
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def create(conn):
    """Create all tables, indexes, triggers and views."""
    conn.executescript(SCHEMA_FILE.read_text(encoding="utf-8"))


def _get_or_create(conn, select_sql, insert_sql, params):
    """Return the id of the row found by select_sql, inserting it if missing."""
    row = conn.execute(select_sql, params).fetchone()
    if row:
        return row[0]
    return conn.execute(insert_sql, params).lastrowid


def add_part(conn, reference, name, cost_cent, stock):
    """Register a spare part and its initial stock."""
    with conn:
        conn.execute(
            "INSERT INTO peca (referencia, nome, custo_cent, stock) VALUES (?, ?, ?, ?)",
            (reference, name, cost_cent, stock),
        )


def add_unit(conn, brand, model, category, serial, color, cost_cent, day,
             storage_gb=None):
    """Register the arrival of a physical unit and return its id.

    The brand and the model are created the first time they show up.
    """
    with conn:  # one transaction: commit on success, rollback on error
        brand_id = _get_or_create(
            conn,
            "SELECT id FROM marca WHERE nome = ?",
            "INSERT INTO marca (nome) VALUES (?)",
            (brand,),
        )
        model_id = _get_or_create(
            conn,
            "SELECT id FROM modelo WHERE marca_id = ? AND nome = ? AND categoria = ?",
            "INSERT INTO modelo (marca_id, nome, categoria) VALUES (?, ?, ?)",
            (brand_id, model, category),
        )
        cursor = conn.execute(
            "INSERT INTO unidade (modelo_id, numero_serie, armazenamento_gb, cor,"
            " custo_aquisicao_cent, data_estado) VALUES (?, ?, ?, ?, ?, ?)",
            (model_id, serial, storage_gb, color, cost_cent, day),
        )
        return cursor.lastrowid


def advance(conn, unit_id, state, day, note="", grade=None, price_cent=None,
            labour_cent=0, parts=()):
    """Move a unit to the next state.

    Entering 'diagnostico' or 'reparacao' opens an intervention described by
    note, labour_cent and parts (pairs of part reference and quantity).
    Leaving one of those states closes the open intervention on that day.
    grade is needed for 'classificada' and price_cent for 'a_venda'.
    """
    with conn:
        conn.execute(
            "UPDATE intervencao SET data_fim = ? WHERE unidade_id = ? AND data_fim IS NULL",
            (day, unit_id),
        )
        cursor = conn.execute(
            "UPDATE unidade SET estado = ?, data_estado = ?,"
            " grau = COALESCE(?, grau), preco_cent = COALESCE(?, preco_cent)"
            " WHERE id = ?",
            (state, day, grade, price_cent, unit_id),
        )
        if cursor.rowcount == 0:
            raise LookupError(f"unit {unit_id} does not exist")
        if state in BENCH_STATES:
            intervention_id = conn.execute(
                "INSERT INTO intervencao (unidade_id, tipo, descricao, data_inicio,"
                " mao_obra_cent) VALUES (?, ?, ?, ?, ?)",
                (unit_id, state, note or state, day, labour_cent),
            ).lastrowid
            for reference, quantity in parts:
                part = conn.execute(
                    "SELECT id FROM peca WHERE referencia = ?", (reference,)
                ).fetchone()
                if part is None:
                    raise LookupError(f"part {reference} does not exist")
                conn.execute(
                    "INSERT INTO intervencao_peca (intervencao_id, peca_id, quantidade)"
                    " VALUES (?, ?, ?)",
                    (intervention_id, part["id"], quantity),
                )


def sell(conn, unit_ids, customer_name, customer_email, day, discount_cent=0):
    """Sell one or more units to a customer in a single sale; return its id.

    Each unit is sold for its listed price minus discount_cent. The triggers
    on linha_venda mark the units as sold and create the warranties.
    """
    with conn:
        customer_id = _customer(conn, customer_name, customer_email)
        sale_id = conn.execute(
            "INSERT INTO venda (cliente_id, data) VALUES (?, ?)", (customer_id, day)
        ).lastrowid
        for unit_id in unit_ids:
            cursor = conn.execute(
                "INSERT INTO linha_venda (unidade_id, venda_id, preco_cent)"
                " SELECT id, ?, preco_cent - ? FROM unidade WHERE id = ?",
                (sale_id, discount_cent, unit_id),
            )
            if cursor.rowcount == 0:
                raise LookupError(f"unit {unit_id} does not exist")
        return sale_id


def _customer(conn, name, email):
    """Return the id of the customer with this email, creating it if new."""
    row = conn.execute("SELECT id FROM cliente WHERE email = ?", (email,)).fetchone()
    if row:
        return row["id"]
    return conn.execute(
        "INSERT INTO cliente (nome, email) VALUES (?, ?)", (name, email)
    ).lastrowid


def run_query(conn, sql):
    """Run a SELECT and return (column names, rows)."""
    cursor = conn.execute(sql)
    headers = [column[0] for column in cursor.description]
    return headers, cursor.fetchall()
