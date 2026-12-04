-- 08 · CTE e função de janela (SUM ... OVER)
-- Qual foi a receita de cada mês de 2026 e o acumulado desde janeiro?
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
