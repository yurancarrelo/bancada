-- 09 · CTE e RANK() com PARTITION BY
-- Quais foram as duas vendas com maior margem em cada categoria?
WITH classificacao AS (
    SELECT mo.categoria,
           printf('BNC-%04d', m.unidade_id) AS referencia,
           ma.nome || ' ' || mo.nome        AS equipamento,
           m.preco_cent,
           m.margem_cent,
           RANK() OVER (PARTITION BY mo.categoria
                        ORDER BY m.margem_cent DESC) AS posicao
    FROM v_margem_unidade m
    JOIN unidade u ON u.id = m.unidade_id
    JOIN modelo mo ON mo.id = u.modelo_id
    JOIN marca ma  ON ma.id = mo.marca_id
)
SELECT categoria, posicao, referencia, equipamento, preco_cent, margem_cent
FROM classificacao
WHERE posicao <= 2                 -- não se pode filtrar uma janela no WHERE da mesma consulta
ORDER BY categoria, posicao, referencia;
