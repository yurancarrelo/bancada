"""Draw the entity-relationship diagram of schema.sql as SVG (light and dark).

The tables, columns and foreign keys are read from a real in-memory database,
so the diagram cannot drift away from the schema. Only the position of each
box is chosen by hand, in LAYOUT.

Usage: python3 tools/er_diagram.py
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from bancada import db  # noqa: E402  (needs the path set above)

BOX_WIDTH, HEADER, ROW, GAP = 222, 30, 20, 48
MARGIN = 40
COLUMN_X = [MARGIN + i * (BOX_WIDTH + GAP) for i in range(4)]
WIDTH, HEIGHT = COLUMN_X[3] + BOX_WIDTH + MARGIN, 640

# table -> (column of the grid, y of the top of the box)
LAYOUT = {
    "marca": (0, 28), "modelo": (0, 130), "grau": (0, 272),
    "estado": (0, 394), "transicao": (0, 496),
    "unidade": (1, 28), "historico_estado": (1, 300),
    "intervencao": (2, 28), "linha_venda": (2, 250), "garantia": (2, 372),
    "intervencao_peca": (3, 28), "peca": (3, 150),
    "venda": (3, 332), "cliente": (3, 454),
}

THEMES = {
    "claro": {"bg": "#F6F3EC", "text": "#10212B", "blue": "#1B4B8F",
              "accent": "#E8A917", "line": "#D9D3C4", "soft": "#4A5963"},
    "escuro": {"bg": "#0D1620", "text": "#E9EEF2", "blue": "#7FB2E5",
               "accent": "#F2C14E", "line": "#243444", "soft": "#A9B6C1"},
}

MONO = "ui-monospace, 'SF Mono', Menlo, Consolas, 'DejaVu Sans Mono', monospace"
SERIF = "Georgia, 'Times New Roman', serif"


def read_schema():
    """Return {table: {"columns": [(name, type, is_pk)], "fks": [(column, table, column)]}}."""
    conn = db.connect()
    db.create(conn)
    tables = {}
    for (name,) in conn.execute("SELECT name FROM sqlite_schema WHERE type = 'table'"):
        columns = [(c["name"], c["type"], c["pk"] > 0)
                   for c in conn.execute(f"PRAGMA table_info({name})")]
        fks = [(f["from"], f["table"], f["to"])
               for f in conn.execute(f"PRAGMA foreign_key_list({name})")]
        tables[name] = {"columns": columns, "fks": fks}
    conn.close()
    return tables


def row_y(tables, table, column):
    """Vertical centre of the row of a column."""
    names = [name for name, _, _ in tables[table]["columns"]]
    return LAYOUT[table][1] + HEADER + names.index(column) * ROW + ROW / 2 + 4


def box_svg(name, table, colors):
    grid_column, y = LAYOUT[name]
    x = COLUMN_X[grid_column]
    height = HEADER + len(table["columns"]) * ROW + 8
    fk_columns = {column for column, _, _ in table["fks"]}
    parts = [
        f'<rect x="{x}" y="{y}" width="{BOX_WIDTH}" height="{height}" fill="{colors["bg"]}"'
        f' stroke="{colors["text"]}"/>',
        f'<rect x="{x}" y="{y}" width="{BOX_WIDTH}" height="{HEADER}" fill="{colors["blue"]}"/>',
        f'<text x="{x + 10}" y="{y + 20}" font-family="{SERIF}" font-size="15"'
        f' fill="{colors["bg"]}">{name}</text>',
    ]
    for index, (column, kind, is_pk) in enumerate(table["columns"]):
        text_y = y + HEADER + index * ROW + ROW / 2 + 8
        tag = "PK" if is_pk else ""
        tag += (" FK" if tag else "FK") if column in fk_columns else ""
        weight = ' font-weight="bold"' if is_pk else ""
        parts.append(
            f'<text x="{x + 10}" y="{text_y}" font-size="11.5" fill="{colors["text"]}"{weight}>'
            f'{column}</text>')
        parts.append(
            f'<text x="{x + BOX_WIDTH - 10}" y="{text_y}" font-size="10" text-anchor="end"'
            f' fill="{colors["soft"]}">{kind.lower()}'
            f'<tspan fill="{colors["accent"]}" font-weight="bold"> {tag}</tspan></text>'
            if tag else
            f'<text x="{x + BOX_WIDTH - 10}" y="{text_y}" font-size="10" text-anchor="end"'
            f' fill="{colors["soft"]}">{kind.lower()}</text>')
    return "".join(parts)


def edge_svg(tables, child, column, parent, parent_column, colors):
    """Curve from the foreign key row to the referenced row.

    The child end gets a crow's foot ("many") unless the foreign key is also
    the whole primary key, in which case the relation is one-to-one.
    """
    child_grid, parent_grid = LAYOUT[child][0], LAYOUT[parent][0]
    y1, y2 = row_y(tables, child, column), row_y(tables, parent, parent_column)
    if child_grid == parent_grid:
        # Same grid column: loop out through the gap on one side. The first
        # column loops left, towards the margin; the others loop right.
        side = -1 if child_grid == 0 else 1
        x1 = x2 = COLUMN_X[child_grid] + (BOX_WIDTH if side == 1 else 0)
        c1 = c2 = x1 + side * (12 + min(abs(y2 - y1), 240) / 8)
    else:
        side = 1 if parent_grid > child_grid else -1
        x1 = COLUMN_X[child_grid] + (BOX_WIDTH if side == 1 else 0)
        x2 = COLUMN_X[parent_grid] + (0 if side == 1 else BOX_WIDTH)
        c1, c2 = x1 + side * GAP * 0.6, x2 - side * GAP * 0.6
    primary_key = [name for name, _, is_pk in tables[child]["columns"] if is_pk]
    if primary_key == [column]:
        end = f'M{x1 + side * 6} {y1 - 5}v10'                       # bar: exactly one
    else:
        end = f'M{x1 + side * 9} {y1}L{x1} {y1 - 5}M{x1 + side * 9} {y1}L{x1} {y1 + 5}'
    return (f'<path d="M{x1} {y1}C{c1} {y1} {c2} {y2} {x2} {y2}{end}" fill="none"'
            f' stroke="{colors["blue"]}" stroke-width="1.4"/>'
            f'<circle cx="{x2}" cy="{y2}" r="3" fill="{colors["blue"]}"/>')


def diagram_svg(tables, colors):
    edges = "".join(edge_svg(tables, child, column, parent, parent_column, colors)
                    for child, table in tables.items()
                    for column, parent, parent_column in table["fks"])
    boxes = "".join(box_svg(name, table, colors) for name, table in tables.items())
    legend = ("PK chave primária · FK chave estrangeira · "
              "ponto = lado «um» · pé de galinha = lado «muitos» · traço = no máximo um")
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}"'
        f' width="{WIDTH}" height="{HEIGHT}" font-family="{MONO}" role="img"'
        f' aria-label="Diagrama entidade-relação da base de dados bancada">'
        f'<rect width="{WIDTH}" height="{HEIGHT}" fill="{colors["bg"]}"/>'
        f'{boxes}{edges}'
        f'<text x="{COLUMN_X[1]}" y="{HEIGHT - 20}" font-size="11" fill="{colors["soft"]}">'
        f'{legend}</text></svg>\n')


def main():
    tables = read_schema()
    missing = set(tables) ^ set(LAYOUT)
    if missing:
        sys.exit(f"LAYOUT and schema.sql disagree about: {sorted(missing)}")
    for theme, colors in THEMES.items():
        path = ROOT / "docs" / f"er-{theme}.svg"
        path.write_text(diagram_svg(tables, colors), encoding="utf-8")
        print(f"wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
