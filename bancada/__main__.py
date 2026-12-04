"""Command line interface: python3 -m bancada <command> ..."""

import argparse
import sqlite3
import sys
from datetime import date
from pathlib import Path

from bancada import catalog, db, seed
from bancada.table import format_table

QUERY_DIR = Path(__file__).resolve().parent.parent / "consultas"
CATEGORIES = ("telemovel", "portatil", "tablet", "auriculares")
STATES = ("diagnostico", "reparacao", "classificada", "a_venda")


def euros_to_cents(text):
    """'199,90' or '199.90' -> 19990"""
    return round(float(text.replace(",", ".")) * 100)


def part_and_quantity(text):
    """'BAT-TEL' -> ('BAT-TEL', 1); 'BAT-TEL:2' -> ('BAT-TEL', 2)"""
    reference, _, quantity = text.partition(":")
    return reference, int(quantity or 1)


def build_parser():
    parser = argparse.ArgumentParser(
        prog="python3 -m bancada",
        description="Base de dados de uma loja (fictícia) de eletrónica recondicionada.")
    parser.add_argument("--bd", default="bancada.db",
                        help="ficheiro da base de dados (por omissão: bancada.db)")
    commands = parser.add_subparsers(dest="command", required=True, metavar="comando")
    today = date.today().isoformat()

    p = commands.add_parser("criar", help="criar a base de dados a partir de schema.sql")
    p.add_argument("--exemplo", action="store_true",
                   help="preencher com os dados de exemplo (fictícios)")

    p = commands.add_parser("entrada", help="registar a entrada de uma unidade")
    p.add_argument("marca")
    p.add_argument("modelo")
    p.add_argument("categoria", choices=CATEGORIES)
    p.add_argument("numero_serie")
    p.add_argument("--cor", default="preto")
    p.add_argument("--gb", type=int, help="armazenamento em GB")
    p.add_argument("--custo", type=euros_to_cents, required=True,
                   help="custo de aquisição em euros")
    p.add_argument("--data", default=today, help="AAAA-MM-DD (por omissão: hoje)")

    p = commands.add_parser("avancar", help="passar uma unidade ao estado seguinte")
    p.add_argument("unidade", type=int, help="id da unidade")
    p.add_argument("estado", choices=STATES)
    p.add_argument("--nota", default="", help="descrição do diagnóstico ou da reparação")
    p.add_argument("--mao-obra", type=euros_to_cents, default=0,
                   help="mão de obra da intervenção, em euros")
    p.add_argument("--peca", type=part_and_quantity, action="append", default=[],
                   metavar="REF[:QTD]", help="peça usada (pode repetir-se)")
    p.add_argument("--grau", choices="ABC", help="obrigatório para classificada")
    p.add_argument("--preco", type=euros_to_cents, help="obrigatório para a_venda")
    p.add_argument("--data", default=today, help="AAAA-MM-DD (por omissão: hoje)")

    p = commands.add_parser("vender", help="vender uma ou mais unidades a um cliente")
    p.add_argument("unidades", type=int, nargs="+", metavar="unidade")
    p.add_argument("--cliente", required=True, help="nome do cliente")
    p.add_argument("--email", required=True)
    p.add_argument("--desconto", type=euros_to_cents, default=0,
                   help="desconto por unidade, em euros")
    p.add_argument("--data", default=today, help="AAAA-MM-DD (por omissão: hoje)")

    p = commands.add_parser("consulta", help="correr uma consulta da pasta consultas/")
    p.add_argument("qual", nargs="?",
                   help="número da consulta ou caminho de um ficheiro .sql; "
                        "sem argumento, lista as consultas")

    p = commands.add_parser("catalogo", help="gerar o catálogo web estático")
    p.add_argument("--saida", default="index.html", help="ficheiro HTML a escrever")
    return parser


def find_query(which):
    """Accept a file path or the number at the start of a file in consultas/."""
    if which.isdigit():
        matches = sorted(QUERY_DIR.glob(f"{int(which):02d}_*.sql"))
        if not matches:
            raise LookupError(f"não há consulta número {which}")
        return matches[0]
    return Path(which)


def run(args):
    if args.command == "consulta" and args.qual is None:
        for path in sorted(QUERY_DIR.glob("*.sql")):
            # The second line of each file holds the business question.
            print(path.stem[:2], path.read_text(encoding="utf-8").splitlines()[1][3:])
        return

    exists = Path(args.bd).exists()
    if args.command == "criar" and exists:
        raise LookupError(f"{args.bd} já existe; apaga-o ou escolhe outro com --bd")
    if args.command != "criar" and not exists:
        raise LookupError(f"{args.bd} não existe; cria-o com: python3 -m bancada criar")

    conn = db.connect(args.bd)
    try:
        run_on_database(conn, args)
    finally:
        conn.close()


def run_on_database(conn, args):
    if args.command == "criar":
        db.create(conn)
        if args.exemplo:
            seed.populate(conn)
        units = conn.execute("SELECT COUNT(*) FROM unidade").fetchone()[0]
        print(f"Base de dados criada em {args.bd} ({units} unidades).")
    elif args.command == "entrada":
        unit = db.add_unit(conn, args.marca, args.modelo, args.categoria,
                           args.numero_serie, args.cor, args.custo, args.data, args.gb)
        print(f"Unidade {unit} registada no estado entrada.")
    elif args.command == "avancar":
        db.advance(conn, args.unidade, args.estado, args.data, note=args.nota,
                   grade=args.grau, price_cent=args.preco,
                   labour_cent=args.mao_obra, parts=args.peca)
        print(f"Unidade {args.unidade} passou a {args.estado}.")
    elif args.command == "vender":
        sale = db.sell(conn, args.unidades, args.cliente, args.email, args.data,
                       args.desconto)
        print(f"Venda {sale} registada ({len(args.unidades)} unidade(s)).")
    elif args.command == "consulta":
        sql = find_query(args.qual).read_text(encoding="utf-8")
        print(format_table(*db.run_query(conn, sql)))
    elif args.command == "catalogo":
        Path(args.saida).parent.mkdir(parents=True, exist_ok=True)
        Path(args.saida).write_text(catalog.build(conn), encoding="utf-8")
        print(f"Catálogo escrito em {args.saida}.")


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        run(args)
    except sqlite3.DatabaseError as error:
        # A constraint or a trigger said no; nothing was changed.
        print(f"Recusado pela base de dados: {error}", file=sys.stderr)
        return 1
    except (LookupError, OSError) as error:
        print(f"Erro: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
