# Como funciona a bancada

Guia de estudo: o que faz cada ficheiro, cada tabela, cada *trigger* e cada *view*, e porquê. A ordem é a que faz sentido para ler o código pela primeira vez.

## 1. Mapa dos ficheiros

| Ficheiro | O que faz |
| --- | --- |
| `schema.sql` | Toda a base de dados: tabelas, índices, *triggers* e *views*. É o ficheiro principal. |
| `bancada/db.py` | Abre a ligação e tem as quatro operações da loja: `add_part`, `add_unit`, `advance`, `sell`. Não tem regras de negócio, só SQL pela ordem certa. |
| `bancada/seed.py` | Gera os dados de exemplo (fictícios), chamando as funções do `db.py`. |
| `bancada/table.py` | Transforma o resultado de uma consulta numa tabela de texto alinhada. |
| `bancada/catalog.py` | Lê a *view* `v_stock_disponivel` e escreve a página HTML do catálogo. |
| `bancada/__main__.py` | A linha de comandos (`python3 -m bancada ...`), feita com `argparse`. |
| `consultas/*.sql` | Dez consultas comentadas, cada uma com a pergunta a que responde. |
| `tools/er_diagram.py` | Desenha o diagrama entidade-relação em SVG a partir do esquema. |
| `tests/` | Testes com `unittest`, em base de dados em memória. |
| `.github/workflows/ci.yml` | Corre os testes em Python 3.10 e 3.13 em cada *push*. |
| `.github/workflows/pages.yml` | Cria a base de dados de exemplo, gera o catálogo e publica-o no GitHub Pages. |

## 2. O esquema, tabela a tabela

### Convenções

- **Dinheiro em cêntimos** (`preco_cent`, `custo_cent`): inteiros não têm erros de arredondamento. `19990` são 199,90 €.
- **Datas em texto `AAAA-MM-DD`.** O SQLite não tem tipo de data. A restrição `CHECK (data_estado IS date(data_estado))` funciona assim: a função `date()` devolve a data normalizada, ou `NULL` se o texto não for uma data. Se o texto for igual à sua versão normalizada, é uma data ISO válida (`2026-02-30` é normalizado para `2026-03-02`, logo é recusado). Usa-se `IS` em vez de `=` por causa do `NULL`: com `=`, comparar com `NULL` dá `NULL`, e um `CHECK` só falha quando o resultado é falso, por isso um texto como `'ontem'` passava. Com `IS`, a comparação dá falso e o texto é recusado.
- **`STRICT`** no fim de cada `CREATE TABLE`: o SQLite, por omissão, deixa guardar `'abc'` numa coluna `INTEGER`. Com `STRICT`, recusa.
- **`PRAGMA foreign_keys = ON`**: no SQLite as chaves estrangeiras vêm desligadas e ligam-se por ligação. O `db.connect()` liga-as sempre.

### Tabelas de referência

- **`estado`** (`codigo`, `ordem`): os seis estados do percurso. A coluna `ordem` serve para ordenar resultados (consultas 02 e 10).
- **`transicao`** (`de`, `para`): as mudanças de estado permitidas. A chave primária é o par `(de, para)`. O que não estiver aqui é recusado por um *trigger*. É uma máquina de estados guardada em dados: para permitir uma mudança nova, basta um `INSERT`.
- **`grau`** (`codigo`, `descricao`, `meses_garantia`): A, B e C, com a garantia que a loja dá a cada um.

### Catálogo

- **`marca`** (`id`, `nome` único).
- **`modelo`** (`id`, `marca_id`, `nome`, `categoria`): pertence a uma marca. `UNIQUE (marca_id, nome)` impede o mesmo modelo duas vezes na mesma marca. A `categoria` é validada por um `CHECK ... IN (...)`.

Porquê duas tabelas e não o nome da marca escrito em cada unidade? Normalização: se o nome da marca estivesse repetido em 80 linhas, corrigir um erro obrigava a mudar 80 linhas, e bastava falhar uma para a base de dados ficar incoerente.

### Unidades

- **`unidade`**: uma linha por aparelho físico. Tem o modelo, o número de série (único), o custo de aquisição, o estado atual, a data em que entrou nesse estado, o grau e o preço (estes dois começam a `NULL`).

Duas restrições com nome ligam colunas da mesma linha:

```sql
CONSTRAINT classificada_tem_grau
    CHECK (grau IS NOT NULL OR estado IN ('entrada', 'diagnostico', 'reparacao')),
CONSTRAINT a_venda_tem_preco
    CHECK (preco_cent IS NOT NULL OR estado NOT IN ('a_venda', 'vendida'))
```

Leem-se assim: «ou tem grau, ou ainda está numa fase em que não precisa dele». Dar nome a uma restrição faz com que a mensagem de erro diga qual falhou.

- **`historico_estado`**: uma linha por cada mudança de estado, com o estado anterior, o novo e a data. Ninguém escreve aqui diretamente: são os *triggers*.

### Trabalho de bancada

- **`intervencao`**: um diagnóstico ou uma reparação feita a uma unidade, com descrição, data de início, data de fim (`NULL` enquanto está aberta) e mão de obra.
- **`peca`**: peças de substituição, com custo e quantidade em stock.
- **`intervencao_peca`**: relação de muitos para muitos. Uma intervenção pode usar várias peças e uma peça é usada em várias intervenções; a tabela do meio guarda os pares e a quantidade. A chave primária é o par `(intervencao_id, peca_id)`.

### Vendas

- **`cliente`** (`nome`, `email` único, com um `CHECK` simples ao formato).
- **`venda`**: o cabeçalho, com cliente e data.
- **`linha_venda`**: uma linha por unidade vendida, com o preço realmente pago (pode ter desconto). **A chave primária é `unidade_id`**: como a chave primária não se repete, a mesma unidade não pode aparecer em duas vendas.
- **`garantia`**: uma por unidade vendida, com início e fim. A chave primária também é `unidade_id` e é chave estrangeira para `linha_venda`: não existe garantia sem venda.

### Índices

O SQLite cria sozinho um índice para cada chave primária e cada `UNIQUE`, mas não para as chaves estrangeiras. Os oito índices do esquema estão lá por causa de consultas concretas, e cada um tem um comentário a dizer qual. Dois merecem atenção:

- `idx_unidade_estado`: a pergunta mais frequente é «o que está à venda?», que filtra por `estado`. Há um teste que usa `EXPLAIN QUERY PLAN` para confirmar que o SQLite usa mesmo este índice.
- `idx_intervencao_aberta`: é um índice **único e parcial** (`WHERE data_fim IS NULL`). Só indexa as intervenções abertas e, por ser único, impede duas abertas na mesma unidade. É uma regra de negócio escrita como índice.

## 3. Os *triggers*, um a um

Um *trigger* é um bloco de SQL que a base de dados corre sozinha antes ou depois de um `INSERT`, `UPDATE` ou `DELETE`. Dentro dele, `NEW` é a linha nova e `OLD` a antiga. `SELECT RAISE(ABORT, 'mensagem')` cancela a instrução e desfaz o que ela já tinha feito.

Usei *triggers* só para regras que precisam de olhar para outras linhas ou tabelas; as outras são `CHECK`.

| *Trigger* | Quando dispara | O que faz |
| --- | --- | --- |
| `unidade_comeca_em_entrada` | antes de inserir uma unidade | Recusa se o estado não for `entrada`. |
| `unidade_transicao_valida` | antes de mudar `estado` | Recusa se o par (estado antigo, estado novo) não existir em `transicao`. |
| `unidade_data_nao_recua` | antes de mudar `data_estado` | Recusa se a data nova for anterior à antiga. |
| `unidade_classificada_exige_diagnostico` | antes de mudar `estado` para `classificada` | Recusa se a unidade não tiver uma intervenção de diagnóstico com data de fim. |
| `unidade_classificada_sem_trabalho_aberto` | idem | Recusa se houver uma intervenção sem data de fim. |
| `unidade_vendida_exige_venda` | antes de mudar `estado` para `vendida` | Recusa se não existir uma `linha_venda` para a unidade. |
| `unidade_regista_entrada` | depois de inserir uma unidade | Escreve a primeira linha do histórico (estado anterior `NULL`). |
| `unidade_regista_mudanca` | depois de mudar `estado` | Escreve uma linha no histórico com `OLD.estado` e `NEW.estado`. |
| `historico_nao_se_altera` | antes de um `UPDATE` ao histórico | Recusa sempre. |
| `historico_nao_se_apaga` | antes de um `DELETE` ao histórico | Recusa sempre. |
| `peca_sai_do_stock` | depois de inserir em `intervencao_peca` | Desconta a quantidade ao stock da peça. |
| `linha_venda_exige_unidade_a_venda` | antes de inserir uma linha de venda | Recusa se a unidade não estiver `a_venda`. |
| `linha_venda_fecha_ciclo` | depois de inserir uma linha de venda | Passa a unidade a `vendida` e cria a garantia. |

Três pormenores que vale a pena saber explicar:

**«Não vai para venda sem diagnóstico e classificação» não tem um *trigger* próprio.** Resulta de três peças: a tabela `transicao` só deixa chegar a `a_venda` vindo de `classificada`; para chegar a `classificada` é preciso um diagnóstico concluído (*trigger*); e uma unidade classificada tem de ter grau (`CHECK`).

**Os *triggers* encadeiam-se.** Ao inserir uma `linha_venda`, o `linha_venda_fecha_ciclo` faz um `UPDATE` à unidade. Esse `UPDATE` dispara os *triggers* da unidade: a transição é validada, a data é comparada, o `unidade_vendida_exige_venda` encontra a linha de venda (que já existe, porque este *trigger* é `AFTER`), e o `unidade_regista_mudanca` escreve o histórico. Se algum recusar, a linha de venda também não fica.

**O stock negativo é recusado por um `CHECK`, não pelo *trigger*.** O `peca_sai_do_stock` só faz a subtração. Se o resultado for negativo, o `CHECK (stock >= 0)` da tabela `peca` falha, e a falha desfaz tudo, incluindo a linha em `intervencao_peca` que tinha disparado o *trigger*.

Sobre a garantia: a data de fim é calculada com `date(v.data, '+' || g.meses_garantia || ' months')`. O operador `||` junta texto, por isso para o grau B fica `date('2026-12-04', '+24 months')`, que dá `2028-12-04`.

## 4. As *views*, uma a uma

Uma *view* é uma consulta com nome. Não guarda dados: é recalculada sempre que se lê.

- **`v_stock_disponivel`**: as unidades com `estado = 'a_venda'`, já com a marca, o modelo, a descrição do grau e os meses de garantia (quatro `JOIN`). A referência `BNC-0007` é construída com `printf('BNC-%04d', u.id)`. É a única fonte do catálogo web.
- **`v_custo_unidade`**: por unidade, o custo de aquisição, a soma da mão de obra e a soma das peças (quantidade × custo). As duas somas são **subconsultas** e não `JOIN`. Com `JOIN`, uma reparação com duas peças aparecia em duas linhas e a mão de obra era somada duas vezes; há um teste que apanha exatamente esse erro. O `COALESCE(..., 0)` troca o `NULL` de «não há nada para somar» por zero.
- **`v_margem_unidade`**: para cada unidade vendida, o preço pago menos o custo total, em valor e em percentagem. O `100.0` (com casa decimal) força a divisão a ser real e não inteira.
- **`v_tempo_bancada`**: junta o histórico consigo próprio (*self join*): a linha em que a unidade entrou (`estado_novo = 'entrada'`) com a linha em que foi para venda (`estado_novo = 'a_venda'`). A diferença de `julianday()` dá os dias. Unidades que ainda não chegaram à venda não aparecem.
- **`v_tempo_medio_bancada`**: a média e o máximo da *view* anterior, por categoria.
- **`v_garantias_a_expirar`**: garantias cuja data de fim está entre hoje e daqui a 90 dias, com o cliente a avisar. Depende de `date('now')`, por isso o resultado muda de dia para dia.

## 5. O Python, ficheiro a ficheiro

### `db.py`

- `connect(path)` abre a ligação, põe `row_factory = sqlite3.Row` (para ler colunas pelo nome, como `row["estado"]`) e liga as chaves estrangeiras.
- `create(conn)` lê o `schema.sql` e executa-o com `executescript`.
- Cada operação está dentro de `with conn:`. Isto é uma **transação**: se tudo correr bem, faz `COMMIT` no fim; se houver uma exceção, faz `ROLLBACK` e a base de dados fica como estava.
- `add_unit` cria a marca e o modelo se ainda não existirem (`_get_or_create`) e insere a unidade.
- `advance` faz três coisas por esta ordem: fecha a intervenção aberta (se houver), muda o estado e, se o novo estado for `diagnostico` ou `reparacao`, abre uma intervenção nova com as peças usadas. A ordem importa: para classificar, o diagnóstico tem de estar fechado antes de o *trigger* verificar. O `COALESCE(?, grau)` quer dizer «usa o valor novo se o deram; se não, mantém o que lá está».
- `sell` cria (ou encontra) o cliente, insere a venda e uma linha por unidade. O preço vem da própria unidade através de um `INSERT ... SELECT`. Não mexe no estado nem na garantia: isso é com os *triggers*.
- Os valores passam sempre por `?` (parâmetros), nunca colados no texto do SQL. É o que evita injeção de SQL.

Quando uma regra falha, o SQLite lança `sqlite3.IntegrityError` com a mensagem do `RAISE` ou o nome da restrição. O `db.py` não a apanha; é a linha de comandos que a mostra.

### `seed.py`

Usa `random.Random(2026)`: um gerador com semente fixa devolve sempre a mesma sequência, por isso os dados saem sempre iguais (há um teste que gera duas bases de dados e as compara). Para cada unidade, sorteia primeiro a história toda (se tem reparação, que grau, que preço, quanto tempo demora cada passo) e depois reproduz os passos um a um com as funções do `db.py`, parando quando um passo calharia depois do dia de referência (2026-12-01). É assim que ficam unidades a meio do percurso.

O `for ... else` do Python: o bloco `else` só corre se o ciclo acabar sem `break`, ou seja, se a unidade chegou mesmo a ir para venda.

### `table.py`

`format_table` calcula a largura de cada coluna (o maior texto que lá aparece), alinha os números à direita e o resto à esquerda. As colunas cujo nome acaba em `_cent` são mostradas em euros por `format_euros`.

### `catalog.py`

Uma consulta (`STOCK_SQL`) vai buscar o stock e junta, com `group_concat`, as descrições das reparações de cada unidade. A página é montada com *f-strings*. Todo o texto que vem da base de dados passa por `html.escape`, para que um modelo chamado `<script>` apareça como texto e não como código (há um teste para isto).

O CSS usa variáveis (`--fundo`, `--texto`, ...) definidas duas vezes: uma para o modo claro e outra dentro de `@media (prefers-color-scheme: dark)`. O friso de azulejos no topo é um SVG pequeno embutido no CSS. Não há ficheiros externos. O JavaScript (cerca de dez linhas) só mostra e trata o filtro por grau; sem ele, o filtro fica escondido e a página funciona na mesma.

### `__main__.py`

`build_parser` declara os comandos com `argparse`. `run` verifica se o ficheiro da base de dados existe e abre a ligação; `run_on_database` executa o comando. `main` apanha os erros: uma recusa da base de dados vira a mensagem «Recusado pela base de dados: ...» e o programa sai com código 1, sem *traceback*.

### `tools/er_diagram.py`

Cria uma base de dados em memória com o `schema.sql` e pergunta-lhe o que tem: `PRAGMA table_info(tabela)` dá as colunas e `PRAGMA foreign_key_list(tabela)` dá as chaves estrangeiras. A posição de cada caixa está escrita à mão no dicionário `LAYOUT`; as linhas são curvas de Bézier entre a linha da chave estrangeira e a linha da coluna referenciada. O ficheiro é escrito duas vezes, com as cores do modo claro e do modo escuro.

## 6. Os testes

- `tests/helpers.py`: a classe `DatabaseTestCase` cria uma base de dados em memória nova antes de cada teste e tem atalhos (`new_unit`, `unit_for_sale`, `sell`). O `assert_refused` executa uma instrução e confirma que a base de dados a recusa com a mensagem esperada.
- `tests/test_schema.py`: um teste por restrição e por *trigger*, sempre a tentar violar a regra. Vários confirmam também que, depois da recusa, nada mudou (a transação foi desfeita).
- `tests/test_views.py`: dados pequenos com resultado calculado à mão.
- `tests/test_app.py`: dados de exemplo, catálogo, tabelas de texto e linha de comandos de ponta a ponta, num ficheiro temporário.

Um pormenor: quando há vários *triggers* `BEFORE` na mesma tabela, o SQLite não garante a ordem em que correm. Por isso alguns testes só verificam que a base de dados recusou, e não qual das mensagens apareceu.

Para testar a «segunda rede» da venda dupla (a chave primária de `linha_venda`), o teste apaga primeiro o *trigger* que normalmente responde antes, com `DROP TRIGGER`.

## 7. A publicação

O `pages.yml` tem dois *jobs*. O `build` cria a base de dados de exemplo, gera o `_site/index.html` e entrega a pasta com `actions/upload-pages-artifact`. O `deploy` publica-a com `actions/deploy-pages`. A base de dados não vai para o repositório nem para o site: é reconstruída de cada vez, e só a página HTML é publicada.

## 8. Perguntas para treinar

1. Porque é que `linha_venda` tem `unidade_id` como chave primária e não um `id` próprio?
2. O que acontece, passo a passo, quando se insere uma linha em `linha_venda`?
3. Porque é que `v_custo_unidade` usa subconsultas em vez de `JOIN`?
4. Qual é a diferença entre `WHERE` e `HAVING` na consulta 03?
5. Porque é que a consulta 09 precisa de uma CTE para filtrar `posicao <= 2`?
6. O que faz o `with conn:` e o que acontecia sem ele se a venda de duas unidades falhasse na segunda?
7. Como se acrescentava a possibilidade de retirar uma unidade da venda e devolvê-la à bancada?
