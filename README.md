<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/capa-bancada-dark.svg">
  <img src="docs/capa-bancada-light.svg" width="100%" alt="bancada: base de dados de uma loja de recondicionados">
</picture>

# bancada

[![CI](https://github.com/yurancarrelo/bancada/actions/workflows/ci.yml/badge.svg)](https://github.com/yurancarrelo/bancada/actions/workflows/ci.yml)

Base de dados SQLite de uma loja fictícia de eletrónica recondicionada, em que as regras do negócio são garantidas pela própria base de dados (restrições, *triggers* e *views*) e não pelo código que a usa.

**Demo ao vivo:** <https://yurancarrelo.github.io/bancada/> (catálogo estático gerado a partir da base de dados em cada *push*).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/captura-escura.png">
  <img src="docs/captura-clara.png" alt="Catálogo web da Bancada: grelha de telemóveis recondicionados com referência, grau de estado, preço e garantia" width="100%">
</picture>

> **Dados fictícios.** A loja não existe e não se vende nada. As marcas (Lontra, Quartzo, Bruma, Salina), os modelos, os preços, os clientes («Cliente Demo 01», com endereços `@exemplo.invalid`) e os prazos de garantia foram inventados para o exemplo; qualquer coincidência com nomes reais não é intencional. É um projeto pessoal para praticar desenho de bases de dados e SQL.

## A ideia

Cada unidade física (um telemóvel, um portátil) faz um percurso:

```
entrada -> diagnostico -> reparacao -> classificada -> a_venda -> vendida
                 \________________________^
                  (se não houver nada para reparar)
```

O foco do projeto é o ficheiro [`schema.sql`](schema.sql): 14 tabelas normalizadas, 13 *triggers*, 6 *views* e 8 índices. O Python (só biblioteca-padrão) é a cola: uma linha de comandos pequena e um gerador de catálogo em HTML.

## Diagrama entidade-relação

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/er-escuro.svg">
  <img src="docs/er-claro.svg" alt="Diagrama entidade-relação com as 14 tabelas e as chaves estrangeiras entre elas" width="100%">
</picture>

O diagrama é desenhado por [`tools/er_diagram.py`](tools/er_diagram.py), que lê as tabelas e as chaves estrangeiras de uma base de dados criada com o `schema.sql`. O CI falha se o diagrama ficar desatualizado.

## Como correr

É preciso Python 3.10 ou mais recente, com SQLite 3.37 ou mais recente (por causa das tabelas `STRICT`). Não há nada para instalar.

```console
$ git clone https://github.com/yurancarrelo/bancada.git
$ cd bancada
$ python3 -m bancada criar --exemplo
Base de dados criada em bancada.db (80 unidades).
$ python3 -m bancada catalogo --saida index.html
Catálogo escrito em index.html.
```

Os dados de exemplo são gerados por [`bancada/seed.py`](bancada/seed.py) com uma semente fixa, por isso a base de dados sai sempre igual. Sem `--exemplo`, fica vazia.

Registar uma unidade e acompanhá-la até à venda (saída real, sobre a base de dados de exemplo):

```console
$ python3 -m bancada entrada Lontra L5 telemovel SN-README-1 --gb 128 --cor areia --custo 95 --data 2026-12-02
Unidade 81 registada no estado entrada.
$ python3 -m bancada avancar 81 a_venda --preco 199 --data 2026-12-03
Recusado pela base de dados: transição de estado não permitida
$ python3 -m bancada avancar 81 diagnostico --nota "Bateria fraca" --data 2026-12-02
Unidade 81 passou a diagnostico.
$ python3 -m bancada avancar 81 reparacao --nota "Bateria nova" --peca BAT-TEL --mao-obra 10 --data 2026-12-03
Unidade 81 passou a reparacao.
$ python3 -m bancada avancar 81 classificada --grau B --data 2026-12-04
Unidade 81 passou a classificada.
$ python3 -m bancada avancar 81 a_venda --preco 199 --data 2026-12-04
Unidade 81 passou a a_venda.
$ python3 -m bancada vender 81 --cliente "Cliente Demo 01" --email cliente01@exemplo.invalid --data 2026-12-04
Venda 43 registada (1 unidade(s)).
$ python3 -m bancada vender 81 --cliente "Cliente Demo 02" --email cliente02@exemplo.invalid --data 2026-12-04
Recusado pela base de dados: a unidade não está à venda
```

Ninguém escreveu a garantia nem o histórico: foram os *triggers*. Depois da venda, a tabela `garantia` tem a linha `81 | 2026-12-04 | 2028-12-04` (grau B: 24 meses) e o `historico_estado` tem os seis passos da unidade.

Todos os comandos aceitam `--bd ficheiro.db` (antes do comando) e têm `--help`.

## Consultas

A pasta [`consultas/`](consultas) tem dez consultas comentadas, da mais simples à mais avançada. `python3 -m bancada consulta` lista-as e `python3 -m bancada consulta 8` corre a número 8.

| N.º | Pergunta de negócio | O que pratica |
| --- | --- | --- |
| 01 | Que telemóveis estão à venda por menos de 300 €? | `SELECT` sobre uma *view*, `WHERE`, `ORDER BY` |
| 02 | Quantas unidades há em cada fase do percurso? | `LEFT JOIN`, `GROUP BY` |
| 03 | Quanto vale o stock à venda de cada marca? | `COUNT`, `SUM`, `MIN`, `MAX`, `HAVING` |
| 04 | Que peças já foram usadas e quais estão a acabar? | `LEFT JOIN`, `COALESCE`, `CASE` |
| 05 | Que unidades à venda não precisaram de reparação? | subconsulta com `NOT EXISTS` |
| 06 | Que unidades custam mais do que a média da sua categoria? | subconsulta correlacionada |
| 07 | Que categoria dá mais margem? | *view* com `JOIN` e agregação |
| 08 | Qual foi a receita de cada mês e o acumulado? | CTE, `SUM() OVER` |
| 09 | Quais foram as duas vendas com maior margem em cada categoria? | CTE, `RANK() OVER (PARTITION BY ...)` |
| 10 | Em que fase é que as unidades ficam mais tempo paradas? | CTE, `LEAD()` sobre o histórico |

Três exemplos, com o resultado real sobre os dados de exemplo (as colunas terminadas em `_cent` estão guardadas em cêntimos e são mostradas em euros):

```console
$ python3 -m bancada consulta 2
estado        unidades
------------  --------
entrada              2
diagnostico          3
reparacao            4
classificada         0
a_venda             27
vendida             44
(6 linhas)
```

```sql
-- 08 · Qual foi a receita de cada mês de 2026 e o acumulado desde janeiro?
WITH mensal AS (
    SELECT strftime('%Y-%m', v.data) AS mes,
           COUNT(*)                  AS unidades,
           SUM(lv.preco_cent)        AS receita_cent
    FROM venda v
    JOIN linha_venda lv ON lv.venda_id = v.id
    WHERE v.data BETWEEN '2026-01-01' AND '2026-12-31'
    GROUP BY mes
)
SELECT mes,
       unidades,
       receita_cent,
       SUM(receita_cent) OVER (ORDER BY mes) AS acumulado_cent
FROM mensal
ORDER BY mes;
```

```console
$ python3 -m bancada consulta 8
mes      unidades  receita_cent  acumulado_cent
-------  --------  ------------  --------------
2026-01         8    1 682,00 €      1 682,00 €
2026-02         4    1 226,00 €      2 908,00 €
2026-03         1      379,00 €      3 287,00 €
2026-05         5    1 155,00 €      4 442,00 €
2026-06         3      897,00 €      5 339,00 €
2026-07         2      238,00 €      5 577,00 €
2026-08         2      898,00 €      6 475,00 €
2026-09         3      647,00 €      7 122,00 €
2026-10         1      249,00 €      7 371,00 €
(9 linhas)
```

```console
$ python3 -m bancada consulta 9
categoria    posicao  referencia  equipamento               preco_cent  margem_cent
-----------  -------  ----------  ------------------------  ----------  -----------
auriculares        1  BNC-0022    Bruma Concha                139,00 €      79,00 €
auriculares        2  BNC-0034    Bruma Concha                129,00 €      76,00 €
portatil           1  BNC-0039    Bruma Caderno 16 Estúdio    779,00 €     480,00 €
portatil           2  BNC-0061    Bruma Caderno 16 Estúdio    769,00 €     427,00 €
tablet             1  BNC-0063    Salina Lousa 10             239,00 €     139,00 €
tablet             2  BNC-0049    Lontra Placa 11             259,00 €     133,00 €
telemovel          1  BNC-0046    Quartzo Q9                  379,00 €     173,00 €
telemovel          2  BNC-0032    Quartzo Q9                  379,00 €     172,00 €
telemovel          2  BNC-0052    Quartzo Q9                  379,00 €     172,00 €
(9 linhas)
```

(Em telemóveis há um empate no segundo lugar, e o `RANK()` mostra os dois.)

## Regras de negócio e quem as garante

A regra geral do esquema: se a regra só olha para a própria linha, é uma restrição (`CHECK`, `UNIQUE`, chave); se precisa de olhar para outras linhas ou tabelas, é um *trigger*.

| Regra | Garantida por |
| --- | --- |
| Uma unidade nova começa sempre em `entrada` | *trigger* `unidade_comeca_em_entrada` |
| Os estados seguem o percurso, sem saltos nem recuos | tabela `transicao` + *trigger* `unidade_transicao_valida` |
| As datas dos estados não andam para trás | *trigger* `unidade_data_nao_recua` |
| Não há classificação sem um diagnóstico concluído | *trigger* `unidade_classificada_exige_diagnostico` |
| Não há classificação com uma intervenção ainda aberta | *trigger* `unidade_classificada_sem_trabalho_aberto` |
| Uma unidade classificada tem grau (A, B ou C) | `CHECK classificada_tem_grau` + chave estrangeira para `grau` |
| Não vai para venda sem diagnóstico e classificação | o único caminho para `a_venda` passa por `classificada` (as três regras acima) |
| Uma unidade à venda tem preço | `CHECK a_venda_tem_preco` |
| Só se vende o que está à venda | *trigger* `linha_venda_exige_unidade_a_venda` |
| Uma unidade não é vendida duas vezes | o *trigger* anterior e, como segunda rede, a chave primária de `linha_venda` (`unidade_id`) |
| Uma unidade só fica `vendida` através de uma venda | *trigger* `unidade_vendida_exige_venda` |
| A venda fecha o percurso e cria a garantia (meses conforme o grau) | *trigger* `linha_venda_fecha_ciclo` |
| Cada mudança de estado fica no histórico | *triggers* `unidade_regista_entrada` e `unidade_regista_mudanca` |
| O histórico não se altera nem se apaga | *triggers* `historico_nao_se_altera` e `historico_nao_se_apaga` |
| Usar uma peça tira-a do stock, e o stock não fica negativo | *trigger* `peca_sai_do_stock` + `CHECK (stock >= 0)` |
| No máximo uma intervenção aberta por unidade | índice único parcial `idx_intervencao_aberta` |
| Números de série, referências de peças e emails não se repetem | `UNIQUE` |
| Datas são datas ISO válidas; valores em dinheiro não são negativos | `CHECK` |
| Uma coluna `INTEGER` só aceita inteiros | tabelas `STRICT` |
| Não se apaga o que é referenciado (um modelo com unidades, uma venda com garantia) | chaves estrangeiras com `PRAGMA foreign_keys = ON` |

As *views*: `v_stock_disponivel` (o que o catálogo mostra), `v_custo_unidade` e `v_margem_unidade` (quanto custou e quanto rendeu cada unidade), `v_tempo_bancada` e `v_tempo_medio_bancada` (dias entre a entrada e a ida para venda) e `v_garantias_a_expirar` (garantias que acabam nos próximos 90 dias).

A explicação passo a passo de cada tabela, *trigger*, *view* e ficheiro está em [`docs/COMO-FUNCIONA.md`](docs/COMO-FUNCIONA.md).

## Testes

```console
$ python3 -m unittest
.................................................................
----------------------------------------------------------------------
Ran 65 tests in 0.302s

OK
```

Os testes usam uma base de dados em memória, nova para cada teste. Cada restrição e cada *trigger* tem um teste que tenta violar a regra e confirma que a base de dados recusa; as *views* são comparadas com valores calculados à mão para dados pequenos; o catálogo e a linha de comandos são testados de ponta a ponta. O CI corre-os em Python 3.10 e 3.13.

## Decisões de desenho

- **Porquê SQLite.** Vem com o Python, a base de dados é um ficheiro e os testes correm em memória em menos de um segundo. Para um projeto de estudo com um só utilizador chega, e tem mais do que parece: chaves estrangeiras, `CHECK`, *triggers*, *views*, CTE e funções de janela.
- **Regras na base de dados, não no Python.** O módulo `db.py` limita-se a emitir o SQL pela ordem certa, dentro de uma transação. Se alguém abrir o ficheiro com outra ferramenta, as regras continuam lá.
- **Dinheiro em cêntimos inteiros.** O SQLite não tem tipo decimal, e somar euros em vírgula flutuante dá erros de arredondamento.
- **Datas em texto ISO (`AAAA-MM-DD`).** O SQLite não tem tipo de data. Um `CHECK (data IS date(data))` recusa datas impossíveis, e o formato ISO ordena-se bem como texto.
- **Tabelas `STRICT`.** Sem isto, o SQLite deixaria guardar texto numa coluna `INTEGER`.
- **Estados, transições e graus em tabelas.** Acrescentar uma transição (por exemplo, retirar uma unidade da venda) é um `INSERT` em `transicao`, não uma alteração a um *trigger*.
- **Uma só data de estado na unidade.** A data de entrada não está repetida na tabela `unidade`: lê-se do histórico.
- **Nomes em português sem acentos** em tabelas e colunas; identificadores e comentários em inglês no Python e no `schema.sql`; comentários em português nas consultas, porque são material de estudo.

### O que mudaria em PostgreSQL ou SQL Server

Não testei o esquema noutro motor; isto é o que sei que teria de mudar.

- **Tipos:** `DATE` para as datas e `NUMERIC(10,2)` para o dinheiro, o que dispensa os `CHECK` de formato e as tabelas `STRICT`. Chaves geradas com `GENERATED ... AS IDENTITY` (PostgreSQL) ou `IDENTITY` (SQL Server).
- ***Triggers*:** em PostgreSQL, cada um passa a ser uma função em PL/pgSQL com `RAISE EXCEPTION`. Em SQL Server não há `BEFORE`: usam-se *triggers* `AFTER` ou `INSTEAD OF`, que disparam uma vez por instrução e leem as tabelas `inserted` e `deleted`, por isso têm de ser escritos a pensar em várias linhas de cada vez.
- **Funções:** `date('now')` e `julianday()` passam a `CURRENT_DATE` e subtração de datas (PostgreSQL) ou `GETDATE()`, `DATEDIFF` e `DATEADD` (SQL Server); `group_concat` passa a `string_agg`; `printf` e `strftime` passam a `format`/`to_char` ou `FORMAT`.
- **Índice parcial:** existe em PostgreSQL com a mesma sintaxe; em SQL Server chama-se índice filtrado.
- **`GROUP BY`:** o SQLite é permissivo; o SQL Server exige todas as colunas não agregadas no `GROUP BY` e não aceita o nome de uma coluna calculada (como `mes` na consulta 08).
- **Permissões:** num servidor daria para tirar à aplicação o direito de escrever no histórico ou de apagar *triggers* (`GRANT`/`REVOKE`). Em SQLite, quem abre o ficheiro pode tudo.

## Limitações

- É uma demonstração: não há pagamentos, IVA, faturas, devoluções nem autenticação. Uma unidade vendida fica vendida.
- Os prazos de garantia (36, 24 e 18 meses) são uma política inventada e não pretendem refletir a lei.
- O custo de uma peça é o atual, não o do dia em que foi usada; se o custo mudar, as margens antigas mudam com ele.
- `v_garantias_a_expirar` usa a data de hoje, por isso o resultado muda com o tempo; os dados de exemplo têm como referência o dia 2026-12-01.
- As chaves estrangeiras só são verificadas em ligações que executem `PRAGMA foreign_keys = ON` (o `db.py` fá-lo sempre); os *triggers* e os `CHECK` funcionam em qualquer ligação.
- O SQLite só permite um escritor de cada vez. Não testei acessos concorrentes.
- O catálogo é uma página estática: mostra o stock do momento em que foi gerada. O filtro por grau precisa de JavaScript; sem ele, a página mostra tudo.
- Só testei em Linux (Debian, Python 3.13 e SQLite 3.46) e no CI do GitHub (Ubuntu, Python 3.10 e 3.13).

## Licença

[MIT](LICENSE) © 2026 Yuran Carrelo
