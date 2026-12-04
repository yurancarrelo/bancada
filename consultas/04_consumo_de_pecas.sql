-- 04 · LEFT JOIN com COALESCE
-- Que peças já foram usadas, quantas restam e quais estão a acabar (menos de 5)?
SELECT p.referencia,
       p.nome,
       COALESCE(SUM(ip.quantidade), 0) AS usadas,
       p.stock,
       CASE WHEN p.stock < 5 THEN 'encomendar' ELSE 'ok' END AS aviso
FROM peca p
LEFT JOIN intervencao_peca ip ON ip.peca_id = p.id
GROUP BY p.id
ORDER BY p.stock, p.referencia;
