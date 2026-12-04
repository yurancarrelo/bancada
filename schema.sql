-- bancada: database of a (fictional) refurbished electronics shop.
-- Target: SQLite 3.37+ (STRICT tables). Money is stored in integer cents,
-- dates as ISO text (YYYY-MM-DD). Foreign keys are only enforced when the
-- connection runs PRAGMA foreign_keys = ON (bancada/db.py does it).

PRAGMA foreign_keys = ON;

-- ---------------------------------------------------------------------------
-- Reference data: small lookup tables instead of magic strings
-- ---------------------------------------------------------------------------

-- The life cycle of a physical unit, in order.
CREATE TABLE estado (
    codigo TEXT    NOT NULL PRIMARY KEY,
    ordem  INTEGER NOT NULL UNIQUE
) STRICT;

INSERT INTO estado (codigo, ordem) VALUES
    ('entrada', 1), ('diagnostico', 2), ('reparacao', 3),
    ('classificada', 4), ('a_venda', 5), ('vendida', 6);

-- Allowed state changes. Anything not listed here is refused by a trigger.
CREATE TABLE transicao (
    de   TEXT NOT NULL REFERENCES estado (codigo),
    para TEXT NOT NULL REFERENCES estado (codigo),
    PRIMARY KEY (de, para)
) STRICT;

INSERT INTO transicao (de, para) VALUES
    ('entrada', 'diagnostico'),
    ('diagnostico', 'reparacao'),
    ('diagnostico', 'classificada'),   -- nothing to repair
    ('reparacao', 'classificada'),
    ('classificada', 'a_venda'),
    ('a_venda', 'vendida');

-- Cosmetic grade and the warranty the shop gives for it.
CREATE TABLE grau (
    codigo         TEXT    NOT NULL PRIMARY KEY CHECK (codigo IN ('A', 'B', 'C')),
    descricao      TEXT    NOT NULL,
    meses_garantia INTEGER NOT NULL CHECK (meses_garantia > 0)
) STRICT;

INSERT INTO grau (codigo, descricao, meses_garantia) VALUES
    ('A', 'Como novo', 36),
    ('B', 'Bom estado', 24),
    ('C', 'Marcas de uso', 18);

-- ---------------------------------------------------------------------------
-- Catalogue: brands and models
-- ---------------------------------------------------------------------------

CREATE TABLE marca (
    id   INTEGER PRIMARY KEY,
    nome TEXT NOT NULL UNIQUE
) STRICT;

CREATE TABLE modelo (
    id        INTEGER PRIMARY KEY,
    marca_id  INTEGER NOT NULL REFERENCES marca (id),
    nome      TEXT    NOT NULL,
    categoria TEXT    NOT NULL
        CHECK (categoria IN ('telemovel', 'portatil', 'tablet', 'auriculares')),
    UNIQUE (marca_id, nome)
) STRICT;

-- ---------------------------------------------------------------------------
-- Units: one row per physical device
-- ---------------------------------------------------------------------------

CREATE TABLE unidade (
    id                   INTEGER PRIMARY KEY,
    modelo_id            INTEGER NOT NULL REFERENCES modelo (id),
    numero_serie         TEXT    NOT NULL UNIQUE,
    armazenamento_gb     INTEGER CHECK (armazenamento_gb > 0),  -- NULL: not applicable
    cor                  TEXT    NOT NULL,
    custo_aquisicao_cent INTEGER NOT NULL CHECK (custo_aquisicao_cent >= 0),
    estado               TEXT    NOT NULL DEFAULT 'entrada' REFERENCES estado (codigo),
    data_estado          TEXT    NOT NULL CHECK (data_estado IS date(data_estado)),
    grau                 TEXT    REFERENCES grau (codigo),
    preco_cent           INTEGER CHECK (preco_cent > 0),
    -- Rules that only look at this row are CHECKs, not triggers:
    CONSTRAINT classificada_tem_grau
        CHECK (grau IS NOT NULL OR estado IN ('entrada', 'diagnostico', 'reparacao')),
    CONSTRAINT a_venda_tem_preco
        CHECK (preco_cent IS NOT NULL OR estado NOT IN ('a_venda', 'vendida'))
) STRICT;

-- Append-only log of state changes, written only by triggers.
CREATE TABLE historico_estado (
    id              INTEGER PRIMARY KEY,
    unidade_id      INTEGER NOT NULL REFERENCES unidade (id),
    estado_anterior TEXT    REFERENCES estado (codigo),   -- NULL on arrival
    estado_novo     TEXT    NOT NULL REFERENCES estado (codigo),
    data            TEXT    NOT NULL
) STRICT;

-- ---------------------------------------------------------------------------
-- Bench work: diagnostics, repairs and the parts they use
-- ---------------------------------------------------------------------------

CREATE TABLE intervencao (
    id            INTEGER PRIMARY KEY,
    unidade_id    INTEGER NOT NULL REFERENCES unidade (id),
    tipo          TEXT    NOT NULL CHECK (tipo IN ('diagnostico', 'reparacao')),
    descricao     TEXT    NOT NULL,
    data_inicio   TEXT    NOT NULL CHECK (data_inicio IS date(data_inicio)),
    data_fim      TEXT    CHECK (data_fim IS date(data_fim)),  -- NULL: still open
    mao_obra_cent INTEGER NOT NULL DEFAULT 0 CHECK (mao_obra_cent >= 0),
    CONSTRAINT fim_depois_do_inicio CHECK (data_fim >= data_inicio)
) STRICT;

CREATE TABLE peca (
    id         INTEGER PRIMARY KEY,
    referencia TEXT    NOT NULL UNIQUE,
    nome       TEXT    NOT NULL,
    custo_cent INTEGER NOT NULL CHECK (custo_cent >= 0),
    stock      INTEGER NOT NULL CHECK (stock >= 0)
) STRICT;

-- N:M between interventions and parts.
CREATE TABLE intervencao_peca (
    intervencao_id INTEGER NOT NULL REFERENCES intervencao (id),
    peca_id        INTEGER NOT NULL REFERENCES peca (id),
    quantidade     INTEGER NOT NULL CHECK (quantidade > 0),
    PRIMARY KEY (intervencao_id, peca_id)
) STRICT;

-- ---------------------------------------------------------------------------
-- Sales and warranties
-- ---------------------------------------------------------------------------

CREATE TABLE cliente (
    id    INTEGER PRIMARY KEY,
    nome  TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE CHECK (email LIKE '_%@_%._%')
) STRICT;

CREATE TABLE venda (
    id         INTEGER PRIMARY KEY,
    cliente_id INTEGER NOT NULL REFERENCES cliente (id),
    data       TEXT    NOT NULL CHECK (data IS date(data))
) STRICT;

-- One line per unit sold. The unit is the primary key, so the same unit
-- cannot appear in two sales (or twice in the same sale).
CREATE TABLE linha_venda (
    unidade_id INTEGER PRIMARY KEY REFERENCES unidade (id),
    venda_id   INTEGER NOT NULL REFERENCES venda (id),
    preco_cent INTEGER NOT NULL CHECK (preco_cent > 0)   -- price actually paid
) STRICT;

-- Created by a trigger when the unit is sold; at most one per sold unit.
CREATE TABLE garantia (
    unidade_id  INTEGER PRIMARY KEY REFERENCES linha_venda (unidade_id),
    data_inicio TEXT NOT NULL,
    data_fim    TEXT NOT NULL,
    CHECK (data_fim > data_inicio)
) STRICT;

-- ---------------------------------------------------------------------------
-- Indexes (SQLite does not index foreign keys by itself)
-- ---------------------------------------------------------------------------

-- "What is for sale?" and "how many units per state?" filter on estado.
CREATE INDEX idx_unidade_estado ON unidade (estado);
-- Listing units of a model (joins from modelo to unidade).
CREATE INDEX idx_unidade_modelo ON unidade (modelo_id);
-- Triggers and cost views look up the interventions of one unit.
CREATE INDEX idx_intervencao_unidade ON intervencao (unidade_id);
-- Business rule as an index: at most one open intervention per unit.
CREATE UNIQUE INDEX idx_intervencao_aberta ON intervencao (unidade_id)
    WHERE data_fim IS NULL;
-- Bench-time views look for "when did unit X reach state Y".
CREATE INDEX idx_historico_unidade ON historico_estado (unidade_id, estado_novo);
-- Lines of one sale.
CREATE INDEX idx_linha_venda_venda ON linha_venda (venda_id);
-- Sales of one customer.
CREATE INDEX idx_venda_cliente ON venda (cliente_id);
-- "Which warranties end soon?" is a range scan on the end date.
CREATE INDEX idx_garantia_fim ON garantia (data_fim);

-- ---------------------------------------------------------------------------
-- Triggers: rules that need to look at other rows or tables
-- ---------------------------------------------------------------------------

-- A new unit always starts at the beginning of the life cycle.
CREATE TRIGGER unidade_comeca_em_entrada
BEFORE INSERT ON unidade
WHEN NEW.estado <> 'entrada'
BEGIN
    SELECT RAISE(ABORT, 'uma unidade nova tem de começar no estado entrada');
END;

-- Only the changes listed in transicao are allowed (no skipping, no going back).
CREATE TRIGGER unidade_transicao_valida
BEFORE UPDATE OF estado ON unidade
WHEN NOT EXISTS (SELECT 1 FROM transicao WHERE de = OLD.estado AND para = NEW.estado)
BEGIN
    SELECT RAISE(ABORT, 'transição de estado não permitida');
END;

-- Time only moves forward.
CREATE TRIGGER unidade_data_nao_recua
BEFORE UPDATE OF data_estado ON unidade
WHEN NEW.data_estado < OLD.data_estado
BEGIN
    SELECT RAISE(ABORT, 'a data do novo estado é anterior à do estado atual');
END;

-- No grade (and therefore no sale) without a finished diagnostic.
CREATE TRIGGER unidade_classificada_exige_diagnostico
BEFORE UPDATE OF estado ON unidade
WHEN NEW.estado = 'classificada'
 AND NOT EXISTS (SELECT 1 FROM intervencao
                 WHERE unidade_id = NEW.id
                   AND tipo = 'diagnostico'
                   AND data_fim IS NOT NULL)
BEGIN
    SELECT RAISE(ABORT, 'a unidade não tem um diagnóstico concluído');
END;

-- A unit cannot leave the bench with work still open.
CREATE TRIGGER unidade_classificada_sem_trabalho_aberto
BEFORE UPDATE OF estado ON unidade
WHEN NEW.estado = 'classificada'
 AND EXISTS (SELECT 1 FROM intervencao
             WHERE unidade_id = NEW.id AND data_fim IS NULL)
BEGIN
    SELECT RAISE(ABORT, 'a unidade ainda tem uma intervenção aberta');
END;

-- "vendida" is only reachable through a real sale line.
CREATE TRIGGER unidade_vendida_exige_venda
BEFORE UPDATE OF estado ON unidade
WHEN NEW.estado = 'vendida'
 AND NOT EXISTS (SELECT 1 FROM linha_venda WHERE unidade_id = NEW.id)
BEGIN
    SELECT RAISE(ABORT, 'a unidade só passa a vendida através de uma venda');
END;

-- History: first row when the unit arrives...
CREATE TRIGGER unidade_regista_entrada
AFTER INSERT ON unidade
BEGIN
    INSERT INTO historico_estado (unidade_id, estado_anterior, estado_novo, data)
    VALUES (NEW.id, NULL, NEW.estado, NEW.data_estado);
END;

-- ...and one more row for every state change.
CREATE TRIGGER unidade_regista_mudanca
AFTER UPDATE OF estado ON unidade
BEGIN
    INSERT INTO historico_estado (unidade_id, estado_anterior, estado_novo, data)
    VALUES (NEW.id, OLD.estado, NEW.estado, NEW.data_estado);
END;

-- The history is append-only.
CREATE TRIGGER historico_nao_se_altera
BEFORE UPDATE ON historico_estado
BEGIN
    SELECT RAISE(ABORT, 'o histórico de estados não pode ser alterado');
END;

CREATE TRIGGER historico_nao_se_apaga
BEFORE DELETE ON historico_estado
BEGIN
    SELECT RAISE(ABORT, 'o histórico de estados não pode ser apagado');
END;

-- Using a part takes it out of stock; CHECK (stock >= 0) refuses overuse.
CREATE TRIGGER peca_sai_do_stock
AFTER INSERT ON intervencao_peca
BEGIN
    UPDATE peca SET stock = stock - NEW.quantidade WHERE id = NEW.peca_id;
END;

-- Only units that are for sale can be sold.
CREATE TRIGGER linha_venda_exige_unidade_a_venda
BEFORE INSERT ON linha_venda
WHEN (SELECT estado FROM unidade WHERE id = NEW.unidade_id) IS NOT 'a_venda'
BEGIN
    SELECT RAISE(ABORT, 'a unidade não está à venda');
END;

-- Selling a unit closes its life cycle and starts its warranty.
CREATE TRIGGER linha_venda_fecha_ciclo
AFTER INSERT ON linha_venda
BEGIN
    UPDATE unidade
    SET estado = 'vendida',
        data_estado = (SELECT data FROM venda WHERE id = NEW.venda_id)
    WHERE id = NEW.unidade_id;

    INSERT INTO garantia (unidade_id, data_inicio, data_fim)
    SELECT u.id, v.data, date(v.data, '+' || g.meses_garantia || ' months')
    FROM unidade u
    JOIN grau g ON g.codigo = u.grau
    JOIN venda v ON v.id = NEW.venda_id
    WHERE u.id = NEW.unidade_id;
END;

-- ---------------------------------------------------------------------------
-- Views
-- ---------------------------------------------------------------------------

-- What a customer can buy right now (this is what the web catalogue shows).
CREATE VIEW v_stock_disponivel AS
SELECT u.id                         AS unidade_id,
       printf('BNC-%04d', u.id)     AS referencia,
       ma.nome                      AS marca,
       mo.nome                      AS modelo,
       mo.categoria,
       u.armazenamento_gb,
       u.cor,
       u.grau,
       g.descricao                  AS grau_descricao,
       u.preco_cent,
       g.meses_garantia,
       u.data_estado                AS a_venda_desde
FROM unidade u
JOIN modelo mo ON mo.id = u.modelo_id
JOIN marca ma  ON ma.id = mo.marca_id
JOIN grau g    ON g.codigo = u.grau
WHERE u.estado = 'a_venda';

-- Everything the shop spent on each unit. Subqueries instead of joins so
-- that labour is not counted once per part.
CREATE VIEW v_custo_unidade AS
SELECT u.id AS unidade_id,
       u.custo_aquisicao_cent,
       (SELECT COALESCE(SUM(i.mao_obra_cent), 0)
        FROM intervencao i
        WHERE i.unidade_id = u.id)  AS mao_obra_cent,
       (SELECT COALESCE(SUM(ip.quantidade * p.custo_cent), 0)
        FROM intervencao i
        JOIN intervencao_peca ip ON ip.intervencao_id = i.id
        JOIN peca p              ON p.id = ip.peca_id
        WHERE i.unidade_id = u.id)  AS pecas_cent
FROM unidade u;

-- Profit of each sold unit: price paid minus everything spent on it.
CREATE VIEW v_margem_unidade AS
SELECT lv.unidade_id,
       lv.venda_id,
       lv.preco_cent,
       c.custo_aquisicao_cent + c.mao_obra_cent + c.pecas_cent AS custo_total_cent,
       lv.preco_cent
           - (c.custo_aquisicao_cent + c.mao_obra_cent + c.pecas_cent) AS margem_cent,
       ROUND(100.0 * (lv.preco_cent
           - (c.custo_aquisicao_cent + c.mao_obra_cent + c.pecas_cent))
           / lv.preco_cent, 1) AS margem_pct
FROM linha_venda lv
JOIN v_custo_unidade c ON c.unidade_id = lv.unidade_id;

-- Days between arrival and going on sale, for each unit that got there.
CREATE VIEW v_tempo_bancada AS
SELECT e.unidade_id,
       e.data AS data_entrada,
       s.data AS data_a_venda,
       CAST(julianday(s.data) - julianday(e.data) AS INTEGER) AS dias_em_bancada
FROM historico_estado e
JOIN historico_estado s ON s.unidade_id = e.unidade_id
WHERE e.estado_novo = 'entrada'
  AND s.estado_novo = 'a_venda';

-- Average bench time per category.
CREATE VIEW v_tempo_medio_bancada AS
SELECT mo.categoria,
       COUNT(*)                        AS unidades,
       ROUND(AVG(t.dias_em_bancada), 1) AS media_dias,
       MAX(t.dias_em_bancada)          AS maximo_dias
FROM v_tempo_bancada t
JOIN unidade u ON u.id = t.unidade_id
JOIN modelo mo ON mo.id = u.modelo_id
GROUP BY mo.categoria;

-- Warranties that end within the next 90 days (relative to today).
CREATE VIEW v_garantias_a_expirar AS
SELECT g.unidade_id,
       printf('BNC-%04d', g.unidade_id) AS referencia,
       c.nome  AS cliente,
       c.email,
       g.data_fim,
       CAST(julianday(g.data_fim) - julianday(date('now')) AS INTEGER) AS dias_restantes
FROM garantia g
JOIN linha_venda lv ON lv.unidade_id = g.unidade_id
JOIN venda v        ON v.id = lv.venda_id
JOIN cliente c      ON c.id = v.cliente_id
WHERE g.data_fim BETWEEN date('now') AND date('now', '+90 days');
