-- Oficina ARA 782 · consultas de exemplo (dados fictícios, 2026-12-15)
SELECT * FROM pedidos WHERE cliente_id = 42 ORDER BY criado_em DESC;
SELECT id, total FROM pedidos WHERE DATE(criado_em) = '2026-12-15' AND status = 'pago';
SELECT id, nome FROM clientes WHERE UPPER(nome) = 'ANA SOUZA';
SELECT id, nome FROM produtos WHERE nome LIKE '%teclado%';
SELECT id, nome FROM clientes WHERE cidade = 'Curitiba' OR email = 'ana@exemplo.com';
SELECT * FROM itens_pedido;
SELECT id, nome FROM clientes WHERE id = 1;
SELECT id, nome FROM clientes WHERE id = 2;
SELECT id, nome FROM clientes WHERE id = 3;
SELECT id, nome FROM clientes WHERE id = 4;
