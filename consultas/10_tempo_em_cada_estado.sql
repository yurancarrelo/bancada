-- 10 · CTE e LEAD() sobre o histórico
-- Em que fase do percurso é que as unidades ficam mais tempo paradas?
WITH passos AS (
    SELECT estado_novo AS estado,
           data        AS entrou,
           LEAD(data) OVER (PARTITION BY unidade_id ORDER BY id) AS saiu
    FROM historico_estado
)
SELECT p.estado,
       COUNT(*) AS passagens,
       ROUND(AVG(julianday(p.saiu) - julianday(p.entrou)), 1) AS media_dias,
       CAST(MAX(julianday(p.saiu) - julianday(p.entrou)) AS INTEGER) AS maximo_dias
FROM passos p
JOIN estado e ON e.codigo = p.estado
WHERE p.saiu IS NOT NULL           -- o estado atual ainda não tem data de saída
GROUP BY p.estado
ORDER BY e.ordem;
