-- 03 · Agregações (COUNT, SUM, MIN, MAX) com HAVING
-- Quanto vale o stock à venda de cada marca, nas marcas com pelo menos 3 unidades?
SELECT marca,
       COUNT(*)        AS unidades,
       MIN(preco_cent) AS mais_barata_cent,
       MAX(preco_cent) AS mais_cara_cent,
       SUM(preco_cent) AS valor_total_cent
FROM v_stock_disponivel
GROUP BY marca
HAVING COUNT(*) >= 3               -- HAVING filtra grupos; WHERE filtra linhas
ORDER BY valor_total_cent DESC;
