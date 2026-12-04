-- 07 · JOIN de uma view com tabelas e agregação
-- Que categoria dá mais margem, em valor e em percentagem da receita?
SELECT mo.categoria,
       COUNT(*)                AS vendidas,
       SUM(m.preco_cent)       AS receita_cent,
       SUM(m.custo_total_cent) AS custo_cent,
       SUM(m.margem_cent)      AS margem_cent,
       ROUND(100.0 * SUM(m.margem_cent) / SUM(m.preco_cent), 1) AS margem_pct
FROM v_margem_unidade m
JOIN unidade u ON u.id = m.unidade_id
JOIN modelo mo ON mo.id = u.modelo_id
GROUP BY mo.categoria
ORDER BY margem_cent DESC;
