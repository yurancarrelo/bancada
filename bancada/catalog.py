"""Static web catalogue: one self-contained HTML page with the units for sale.

No templates and no dependencies: the page is built with f-strings and every
value that comes from the database goes through html.escape first.
"""

from html import escape

from bancada.table import format_euros

REPOSITORY_URL = "https://github.com/yurancarrelo/bancada"

# category code -> (heading, pictogram drawn on a 48x48 grid)
CATEGORIES = {
    "telemovel": ("Telemóveis",
                  '<rect x="15" y="6" width="18" height="36" rx="3"/>'
                  '<path d="M21 11h6M22 37h4"/>'),
    "portatil": ("Portáteis",
                 '<rect x="10" y="11" width="28" height="19" rx="2"/>'
                 '<path d="M5 36h38l-3-6H8z"/>'),
    "tablet": ("Tablets",
               '<rect x="7" y="11" width="34" height="26" rx="3"/>'
               '<path d="M12 22v4"/>'),
    "auriculares": ("Auriculares",
                    '<path d="M11 29v-5a13 13 0 0 1 26 0v5"/>'
                    '<rect x="8" y="27" width="7" height="12" rx="3"/>'
                    '<rect x="33" y="27" width="7" height="12" rx="3"/>'),
}

STOCK_SQL = """
    SELECT s.*,
           (SELECT group_concat(i.descricao, ' · ')
            FROM intervencao i
            WHERE i.unidade_id = s.unidade_id
              AND i.tipo = 'reparacao') AS reparacoes
    FROM v_stock_disponivel s
    ORDER BY s.preco_cent, s.unidade_id
"""

CSS = """
:root {
  color-scheme: light dark;
  --fundo: #F6F3EC; --texto: #10212B; --azul: #1B4B8F; --acento: #E8A917;
  --linha: #D9D3C4; --suave: #4A5963;
  --serifa: Georgia, 'Times New Roman', serif;
  --mono: ui-monospace, 'SF Mono', Menlo, Consolas, 'DejaVu Sans Mono', monospace;
  --friso: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='28' height='28'%3E%3Crect width='28' height='28' fill='%23F6F3EC'/%3E%3Cpath d='M0 0h9a9 9 0 0 1-9 9zM28 0v9a9 9 0 0 1-9-9zM0 28v-9a9 9 0 0 1 9 9zM28 28h-9a9 9 0 0 1 9-9z' fill='%231B4B8F'/%3E%3Cpath d='M14 8l6 6-6 6-6-6z' fill='none' stroke='%231B4B8F' stroke-width='1.5'/%3E%3Cpath d='M14 11.5l2.5 2.5-2.5 2.5-2.5-2.5z' fill='%23E8A917'/%3E%3C/svg%3E");
}
@media (prefers-color-scheme: dark) {
  :root {
    --fundo: #0D1620; --texto: #E9EEF2; --azul: #7FB2E5; --acento: #F2C14E;
    --linha: #243444; --suave: #A9B6C1;
    --friso: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='28' height='28'%3E%3Crect width='28' height='28' fill='%230D1620'/%3E%3Cpath d='M0 0h9a9 9 0 0 1-9 9zM28 0v9a9 9 0 0 1-9-9zM0 28v-9a9 9 0 0 1 9 9zM28 28h-9a9 9 0 0 1 9-9z' fill='%237FB2E5'/%3E%3Cpath d='M14 8l6 6-6 6-6-6z' fill='none' stroke='%237FB2E5' stroke-width='1.5'/%3E%3Cpath d='M14 11.5l2.5 2.5-2.5 2.5-2.5-2.5z' fill='%23F2C14E'/%3E%3C/svg%3E");
  }
}
* { box-sizing: border-box; }
[hidden] { display: none !important; }
body {
  margin: 0; background: var(--fundo); color: var(--texto);
  font: 1rem/1.55 system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif;
}
a { color: var(--azul); text-underline-offset: 0.2em; }
a:focus-visible, button:focus-visible { outline: 3px solid var(--acento); outline-offset: 2px; }
.saltar { position: absolute; left: -999rem; }
.saltar:focus { left: 1rem; top: 1rem; background: var(--fundo); padding: 0.5rem 0.75rem; z-index: 1; }
.friso { height: 28px; background: var(--friso) repeat-x; border-bottom: 1px solid var(--linha); }
.pagina { max-width: 72rem; margin: 0 auto; padding: 0 1.25rem; }

.cabecalho { display: grid; gap: 1.5rem 3rem; padding: 3rem 0 2.25rem; align-items: end; }
@media (min-width: 52rem) { .cabecalho { grid-template-columns: 1fr 24rem; } }
.sobretitulo {
  margin: 0 0 0.5rem; font: 0.8rem/1.4 var(--mono);
  letter-spacing: 0.08em; text-transform: uppercase; color: var(--suave);
}
h1 { margin: 0; font: 400 clamp(3rem, 9vw, 5.25rem)/0.95 var(--serifa); letter-spacing: -0.02em; }
h1::after { content: ""; display: block; width: 4.5rem; height: 6px; margin-top: 1.1rem; background: var(--acento); }
.lema { margin: 1.1rem 0 0; max-width: 34rem; font: 1.2rem/1.45 var(--serifa); }
.aviso { margin: 0; padding: 1rem 1.1rem; border: 1px solid var(--texto); font-size: 0.95rem; }
.aviso strong { display: block; font: 0.8rem/1.4 var(--mono); letter-spacing: 0.08em; text-transform: uppercase; margin-bottom: 0.35rem; }

.barra {
  display: flex; flex-wrap: wrap; gap: 0.75rem 2rem; justify-content: space-between; align-items: center;
  padding: 0.85rem 0; border-top: 1px solid var(--texto); border-bottom: 1px solid var(--linha);
}
.barra ul { display: flex; flex-wrap: wrap; gap: 0.25rem 1.5rem; margin: 0; padding: 0; list-style: none; }
.barra a { text-decoration: none; font-weight: 600; }
.barra a:hover { text-decoration: underline; }
.barra small, h2 small { font: 0.8rem var(--mono); color: var(--suave); font-weight: 400; }
.filtro { display: flex; align-items: center; gap: 0.4rem; font-size: 0.9rem; }
.filtro button {
  font: 0.85rem var(--mono); padding: 0.3rem 0.7rem; cursor: pointer;
  background: none; color: var(--texto); border: 1px solid var(--linha);
}
.filtro button[aria-pressed="true"] { background: var(--azul); color: var(--fundo); border-color: var(--azul); }

section { padding-top: 2.75rem; }
h2 { display: flex; align-items: baseline; gap: 0.9rem; margin: 0 0 1rem; font: 400 1.9rem/1.2 var(--serifa); }
.grelha {
  display: grid; grid-template-columns: repeat(auto-fill, minmax(15.5rem, 1fr));
  margin: 0; padding: 0; list-style: none;
  border-top: 1px solid var(--linha); border-left: 1px solid var(--linha);
}
.unidade {
  display: flex; flex-direction: column; padding: 1.1rem 1.15rem 1.2rem;
  border-right: 1px solid var(--linha); border-bottom: 1px solid var(--linha);
}
.topo { display: flex; justify-content: space-between; align-items: flex-start; }
.topo svg { width: 48px; height: 48px; fill: none; stroke: var(--azul); stroke-width: 1.75; stroke-linecap: round; stroke-linejoin: round; }
.ref { font: 0.78rem var(--mono); color: var(--suave); letter-spacing: 0.04em; }
h3 { margin: 0.9rem 0 0.15rem; font: 400 1.3rem/1.25 var(--serifa); }
h3 span { display: block; font: 0.75rem/1.6 var(--mono); letter-spacing: 0.08em; text-transform: uppercase; color: var(--suave); }
.unidade p { margin: 0; }
.dados { font-size: 0.92rem; color: var(--suave); }
.obra { margin-top: 0.5rem !important; font-size: 0.88rem; }
.obra::before { content: ""; display: inline-block; width: 0.5rem; height: 0.5rem; margin-right: 0.45rem; background: var(--acento); transform: rotate(45deg) translateY(-1px); }
.fundo { margin-top: auto !important; padding-top: 1.1rem; display: flex; justify-content: space-between; align-items: center; gap: 0.75rem; }
.preco { font: 600 1.45rem/1 var(--mono); letter-spacing: -0.02em; white-space: nowrap; }
.nota { margin-top: 0.6rem !important; font: 0.75rem/1.4 var(--mono); color: var(--suave); }
.letra {
  flex: none; display: grid; place-items: center; width: 2.1rem; height: 2.1rem;
  font: 1.15rem/1 var(--serifa); border: 1.5px solid var(--azul); color: var(--azul);
}
.grau-A .letra { background: var(--azul); color: var(--fundo); }
.grau-C .letra { border-style: dashed; }

.rodape { margin-top: 3.5rem; padding: 2rem 0 3rem; border-top: 1px solid var(--texto); display: grid; gap: 1.5rem 3rem; font-size: 0.92rem; }
@media (min-width: 52rem) { .rodape { grid-template-columns: 1fr 1fr; } }
.rodape h2 { font-size: 1.25rem; margin-bottom: 0.6rem; }
.rodape dl { margin: 0; display: grid; grid-template-columns: auto 1fr; gap: 0.55rem 0.9rem; align-items: center; }
.rodape dd { margin: 0; }
.rodape p { margin: 0 0 0.7rem; }
code { font: 0.88em var(--mono); }
"""

# Optional: without JavaScript the filter stays hidden and the page works the same.
SCRIPT = """
const filter = document.querySelector('.filtro');
filter.hidden = false;
filter.addEventListener('click', (event) => {
  const chosen = event.target.closest('button');
  if (!chosen) return;
  for (const button of filter.querySelectorAll('button')) {
    button.setAttribute('aria-pressed', button === chosen);
  }
  for (const unit of document.querySelectorAll('.unidade')) {
    unit.hidden = chosen.dataset.grau !== '' && unit.dataset.grau !== chosen.dataset.grau;
  }
});
"""


def plural(count, one, many):
    return f"{count} {one if count == 1 else many}"


def unit_html(unit):
    """One tile of the grid."""
    details = [unit["cor"].capitalize()]
    if unit["armazenamento_gb"]:
        details.insert(0, f"{unit['armazenamento_gb']} GB")
    work = unit["reparacoes"] or "Sem reparações necessárias"
    price = format_euros(unit["preco_cent"]).replace(" ", "&nbsp;")
    return f"""
      <li class="unidade grau-{unit['grau']}" data-grau="{unit['grau']}">
        <div class="topo">
          <svg viewBox="0 0 48 48" aria-hidden="true">{CATEGORIES[unit['categoria']][1]}</svg>
          <span class="ref">{unit['referencia']}</span>
        </div>
        <h3><span>{escape(unit['marca'])}</span>{escape(unit['modelo'])}</h3>
        <p class="dados">{escape(' · '.join(details))}</p>
        <p class="obra">{escape(work)}</p>
        <p class="fundo">
          <span class="preco">{price}</span>
          <span class="letra" aria-hidden="true">{unit['grau']}</span>
        </p>
        <p class="nota"><span class="saltar">Grau {unit['grau']}: </span>{escape(unit['grau_descricao'])}
          · garantia {unit['meses_garantia']} meses</p>
      </li>"""


def build(conn):
    """Return the whole catalogue page as a string."""
    stock = conn.execute(STOCK_SQL).fetchall()
    grades = conn.execute("SELECT * FROM grau ORDER BY codigo").fetchall()

    links, sections = [], []
    for code, (title, _) in CATEGORIES.items():
        units = [unit for unit in stock if unit["categoria"] == code]
        if not units:
            continue
        count = plural(len(units), "unidade", "unidades")
        links.append(f'<li><a href="#{code}">{title}</a> <small>{len(units)}</small></li>')
        sections.append(f"""
    <section id="{code}" aria-labelledby="titulo-{code}">
      <h2 id="titulo-{code}">{title} <small>{count}</small></h2>
      <ul class="grelha">{''.join(unit_html(unit) for unit in units)}
      </ul>
    </section>""")
    if not stock:
        sections.append("\n    <section><p>Neste momento não há unidades à venda.</p></section>")

    buttons = '<button type="button" data-grau="" aria-pressed="true">Todos</button>'
    buttons += "".join(
        f'<button type="button" data-grau="{g["codigo"]}" aria-pressed="false">'
        f'{g["codigo"]}</button>' for g in grades)
    legend = "".join(
        f'<dt class="grau-{g["codigo"]}"><span class="letra">{g["codigo"]}</span></dt>'
        f'<dd><strong>{escape(g["descricao"])}</strong> — garantia de '
        f'{g["meses_garantia"]} meses</dd>' for g in grades)

    return f"""<!DOCTYPE html>
<html lang="pt-PT">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Bancada — catálogo de demonstração</title>
<meta name="description" content="Catálogo de demonstração de uma loja fictícia de eletrónica recondicionada, gerado a partir de uma base de dados SQLite.">
<style>{CSS}</style>
</head>
<body>
<a class="saltar" href="#catalogo">Saltar para o catálogo</a>
<div class="friso" aria-hidden="true"></div>
<div class="pagina">
  <header class="cabecalho">
    <div>
      <p class="sobretitulo">Eletrónica recondicionada · loja de demonstração</p>
      <h1>Bancada</h1>
      <p class="lema">Cada equipamento passa pela bancada — diagnóstico, reparação
        e classificação — antes de chegar a esta montra.</p>
    </div>
    <p class="aviso"><strong>Isto é uma demonstração</strong>
      A loja, as marcas, os modelos e os preços são fictícios e não se vende nada
      nesta página. O catálogo é gerado a partir de uma base de dados SQLite:
      <a href="{REPOSITORY_URL}">ver o código no GitHub</a>.</p>
  </header>

  <nav class="barra" aria-label="Categorias">
    <ul>{''.join(links)}</ul>
    <div class="filtro" hidden><span id="rotulo-filtro">Grau</span>
      <span role="group" aria-labelledby="rotulo-filtro">{buttons}</span></div>
  </nav>

  <main id="catalogo">{''.join(sections)}
  </main>

  <footer class="rodape">
    <div>
      <h2>Graus de estado</h2>
      <dl>{legend}</dl>
    </div>
    <div>
      <h2>De onde vem esta página</h2>
      <p>Estão aqui as {plural(len(stock), "unidade", "unidades")} que a view
        <code>v_stock_disponivel</code> devolve: as que têm diagnóstico concluído,
        grau atribuído e preço, e que ainda não foram vendidas. São regras
        garantidas por restrições e <i>triggers</i> da base de dados.</p>
      <p>Os prazos de garantia são uma política inventada para o exemplo e não
        pretendem refletir a lei. Projeto pessoal de Yuran Carrelo, licença MIT.</p>
    </div>
  </footer>
</div>
<script>{SCRIPT}</script>
</body>
</html>
"""
