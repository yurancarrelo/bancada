-- 02 · LEFT JOIN e GROUP BY
-- Quantas unidades há em cada fase do percurso, incluindo as fases vazias?
SELECT e.codigo AS estado,
       COUNT(u.id) AS unidades     -- COUNT(u.id) ignora os NULL do LEFT JOIN
FROM estado e
LEFT JOIN unidade u ON u.estado = e.codigo
GROUP BY e.codigo
ORDER BY e.ordem;
