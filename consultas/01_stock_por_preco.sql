-- 01 · SELECT sobre uma view, WHERE e ORDER BY
-- Que telemóveis estão à venda por menos de 300 €, do mais barato ao mais caro?
SELECT referencia, marca, modelo, armazenamento_gb, grau, preco_cent
FROM v_stock_disponivel
WHERE categoria = 'telemovel'
  AND preco_cent < 30000          -- o dinheiro está guardado em cêntimos
ORDER BY preco_cent, referencia;
