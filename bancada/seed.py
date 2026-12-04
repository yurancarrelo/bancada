"""Deterministic generator of sample data. Everything here is made up:
the brands, the models, the customers and the prices do not exist.

The data goes through the same functions the CLI uses (add_unit, advance,
sell), so the sample database obeys every rule in schema.sql.
"""

import random
from datetime import date, timedelta

from bancada import db

REFERENCE_DAY = date(2026, 12, 1)  # "today" of the sample data
RANDOM_SEED = 2026                 # same seed, same database
UNIT_COUNT = 80

# brand, model, category, reference price in euros, storage options in GB
MODELS = [
    ("Lontra", "L5", "telemovel", 220, (64, 128)),
    ("Lontra", "L7 Pro", "telemovel", 380, (128, 256)),
    ("Quartzo", "Q3 Mini", "telemovel", 160, (64,)),
    ("Quartzo", "Q9", "telemovel", 450, (256, 512)),
    ("Bruma", "Caderno 14", "portatil", 520, (256, 512)),
    ("Bruma", "Caderno 16 Estúdio", "portatil", 780, (512, 1000)),
    ("Salina", "Folha 13", "portatil", 430, (256,)),
    ("Salina", "Lousa 10", "tablet", 240, (64, 128)),
    ("Lontra", "Placa 11", "tablet", 310, (128, 256)),
    ("Quartzo", "Grão", "auriculares", 60, (None,)),
    ("Bruma", "Concha", "auriculares", 140, (None,)),
]

COLORS = ("preto", "cinzento", "azul-cobalto", "areia", "verde-garrafa")

# reference, name, cost in cents, initial stock
PARTS = [
    ("ECR-TEL", "Ecrã de telemóvel", 3500, 30),
    ("BAT-TEL", "Bateria de telemóvel", 1200, 30),
    ("BAT-PRT", "Bateria de portátil", 2800, 20),
    ("TEC-PRT", "Teclado de portátil", 2200, 12),
    ("ECR-TAB", "Ecrã de tablet", 4000, 10),
    ("BAT-TAB", "Bateria de tablet", 1800, 8),
    ("ALM-AUR", "Almofadas de auriculares", 600, 20),
]

# Per category: (what was done, part used or None, labour in cents)
REPAIRS = {
    "telemovel": [("Ecrã substituído", "ECR-TEL", 2000),
                  ("Bateria nova", "BAT-TEL", 1000),
                  ("Porta de carga limpa e testada", None, 1500)],
    "portatil": [("Bateria nova", "BAT-PRT", 1500),
                 ("Teclado substituído", "TEC-PRT", 2500),
                 ("Limpeza interna e pasta térmica nova", None, 2000)],
    "tablet": [("Ecrã substituído", "ECR-TAB", 2500),
               ("Bateria nova", "BAT-TAB", 1500)],
    "auriculares": [("Almofadas novas", "ALM-AUR", 500)],
}

GRADE_PRICE_FACTOR = {"A": 1.0, "B": 0.85, "C": 0.7}


def populate(conn):
    """Fill an empty database with sample parts, units and sales."""
    rng = random.Random(RANDOM_SEED)
    for part in PARTS:
        db.add_part(conn, *part)

    shelf = []  # (unit id, day it went on sale) of units still for sale
    for number in range(1, UNIT_COUNT + 1):
        brand, model, category, reference_price, storages = rng.choice(MODELS)
        # One unit in five arrived in the last two weeks, so the bench is not empty.
        days_ago = rng.randint(1, 14) if rng.random() < 0.2 else rng.randint(15, 640)
        day = REFERENCE_DAY - timedelta(days=days_ago)
        unit = db.add_unit(
            conn, brand, model, category,
            serial=f"DEMO-{number:04d}",
            color=rng.choice(COLORS),
            cost_cent=round(reference_price * rng.uniform(0.35, 0.5)) * 100,
            day=day.isoformat(),
            storage_gb=rng.choice(storages),
        )
        # Draw the whole story first, then replay it one step at a time and
        # stop when a step would fall after the reference day.
        repair = rng.choice(REPAIRS[category]) if rng.random() < 0.6 else None
        grade = rng.choice("AAB" if repair is None else "ABBC")
        price_cent = (round(reference_price * GRADE_PRICE_FACTOR[grade] / 10) * 10 - 1) * 100
        steps = [(rng.randint(0, 3), "diagnostico", {"note": "Teste geral de funcionamento"})]
        if repair:
            description, part, labour_cent = repair
            steps.append((rng.randint(1, 5), "reparacao", {
                "note": description, "labour_cent": labour_cent,
                "parts": [(part, 1)] if part else []}))
        steps.append((rng.randint(1, 9), "classificada", {"grade": grade}))
        steps.append((rng.randint(0, 2), "a_venda", {"price_cent": price_cent}))
        sale_wait = rng.randint(3, 120) if rng.random() < 0.75 else None

        for wait, state, details in steps:
            day += timedelta(days=wait)
            if day > REFERENCE_DAY:
                break
            db.advance(conn, unit, state, day.isoformat(), **details)
        else:  # no break: the unit is on sale
            if sale_wait is None or day + timedelta(days=sale_wait) > REFERENCE_DAY:
                shelf.append((unit, day))
                continue
            day += timedelta(days=sale_wait)
            basket = [unit]
            # Now and then the customer takes a second unit from the shelf.
            if rng.random() < 0.25 and shelf and shelf[0][1] <= day:
                basket.append(shelf.pop(0)[0])
            customer = rng.randint(1, 12)
            db.sell(conn, basket, f"Cliente Demo {customer:02d}",
                    f"cliente{customer:02d}@exemplo.invalid", day.isoformat(),
                    discount_cent=rng.choice((0, 0, 0, 1000)))
