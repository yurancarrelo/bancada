-- 05 · Subconsulta com NOT EXISTS
-- Que modelos estão esgotados, isto é, sem nenhuma unidade à venda neste momento?
SELECT ma.nome AS marca, mo.nome AS modelo, mo.categoria
FROM modelo mo
JOIN marca ma ON ma.id = mo.marca_id
WHERE NOT EXISTS (
    SELECT 1
    FROM unidade u
    WHERE u.modelo_id = mo.id
      AND u.estado = 'a_venda'
)
ORDER BY marca, modelo;
