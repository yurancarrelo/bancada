-- 06 · Subconsulta correlacionada
-- Que unidades à venda custam mais do que a média da sua própria categoria?
SELECT s.referencia, s.categoria, s.marca, s.modelo, s.grau, s.preco_cent,
       (SELECT CAST(ROUND(AVG(m.preco_cent)) AS INTEGER)
        FROM v_stock_disponivel m
        WHERE m.categoria = s.categoria) AS media_categoria_cent
FROM v_stock_disponivel s
WHERE s.preco_cent > (SELECT AVG(m.preco_cent)   -- recalculada para cada linha de s
                      FROM v_stock_disponivel m
                      WHERE m.categoria = s.categoria)
ORDER BY s.categoria, s.preco_cent DESC;
