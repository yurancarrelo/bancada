-- 05 · Subconsulta com NOT EXISTS
-- Que unidades à venda passaram no diagnóstico sem precisar de nenhuma reparação?
SELECT s.referencia, s.marca, s.modelo, s.grau, s.preco_cent
FROM v_stock_disponivel s
WHERE NOT EXISTS (
    SELECT 1
    FROM intervencao i
    WHERE i.unidade_id = s.unidade_id
      AND i.tipo = 'reparacao'
)
ORDER BY s.referencia;
