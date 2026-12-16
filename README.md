# ARA 782 — Otimizador SQL

![demo](assets/demo.gif)

<img src="assets/logo.svg" width="96" alt="logo ARA 782">

**Consultas reescritas e índices com prova: a oficina que abre o motor da sua SQL, acha a peça que está batendo pino e mostra o ganho em números.**

O ARA 782 analisa consultas SQL (só stdlib do Python, 100% local) e detecta os padrões clássicos que impedem o uso de índice: `SELECT *`, função sobre coluna no `WHERE` (`DATE(criado_em) = ...`, `UPPER(nome) = ...`), `LIKE '%termo%'` com curinga inicial, padrão **N+1** (mesma consulta repetida com literais diferentes), falta de `WHERE`, falta de `LIMIT`, `OR` entre colunas diferentes e desigualdade. Para cada consulta ele entrega uma **ordem de serviço**: os problemas com severidade, a **consulta reescrita** (faixa sargável `[dia, dia+1)`, `UNION` por ramo, `IN (...)`, `LIMIT 100`, colunas explícitas), o **`CREATE INDEX`** sugerido (incl. índice trigram `pg_trgm` para o `LIKE`) e a **prova numérica** antes×depois.

![print da oficina](assets/print.png)

## A prova (modelo de custo)

Estimativa determinística e documentada no código — não é um `EXPLAIN` do seu banco, é para priorizar o conserto: linhas da tabela (mapa conhecido ou 100.000, ajustável no JSON de entrada); antes, sem índice aproveitável, examina a tabela inteira; depois, com reescrita + índice, examina só as linhas que casam (seletividade estimada por predicado) mais a descida na B-tree; 0,004 ms por linha examinada + 0,05 ms fixos por consulta; `SELECT *` multiplica o custo por 2,5. **Confirme sempre com `EXPLAIN ANALYZE` em ambiente de teste antes de aplicar em produção.**

## Exemplo real (demo)

`./bin/ara782 demo` analisa `exemplo/consultas.sql` (10 consultas fictícias, data de referência 2026-12-15; o grupo N+1 vira uma ordem só):

```text
Oficina ARA 782 · Otimizador SQL · 10 consultas, 7 ordens de serviço, 14 problemas
Prova (modelo): 8760.77 ms -> 2.85 ms (ganho estimado de 99.9%)

OS 2 · pedidos (240000 linhas)
  antes : SELECT id, total FROM pedidos WHERE DATE(criado_em) = '2026-12-15' AND status = 'pago';
  [alta] Função DATE() sobre a coluna criado_em (soquete)
  [baixa] Sem LIMIT: resultado sem teto (limitador de giro)
  depois: SELECT id, total FROM pedidos WHERE criado_em >= '2026-12-15' AND criado_em < '2026-12-16' AND status = 'pago' LIMIT 100;
  índice: CREATE INDEX idx_pedidos_status_criado_em ON pedidos (status, criado_em);
  prova : examina 240000 -> 118 linhas · 960.05 ms -> 0.52 ms (1846.2x, -99.9%)

OS 7 · clientes (60000 linhas) · repetida 4x
  antes : SELECT id, nome FROM clientes WHERE id = 1;
  [alta] Padrão N+1: mesma consulta repetida 4x (elevador hidráulico)
  depois: SELECT id, nome FROM clientes WHERE id IN (/* ids do lote */ 1, 2, 3, 4);
  prova : examina 68 -> 20 linhas · 0.47 ms -> 0.13 ms (3.6x, -72.3%)
```

![gráfico antes × depois](assets/grafico.svg)

## Como rodar (CLI)

Requer Python 3.10+ (só biblioteca padrão).

```bash
./bin/ara782 demo                              # ordem de serviço determinística
./bin/ara782 otimizar consultas.sql            # analisa um arquivo .sql
./bin/ara782 otimizar --json consultas.sql     # relatório em JSON (CI/scripts)
cat consultas.sql | ./bin/ara782 otimizar      # ou pelo stdin
./bin/ara782 grafico assets/grafico.svg        # regenera o SVG (determinístico)
./bin/ara782 serve                             # oficina web local
./bin/ara782 --version
```

A entrada também pode ser JSON com o tamanho real das suas tabelas:
`{"consultas": ["SELECT ..."], "linhas_tabela": {"pedidos": 240000}}`.

## Interface web

`./bin/ara782 serve` abre a **oficina mecânica** em <http://127.0.0.1:7820>: painel perfurado com a ferramenta de cada padrão à esquerda, motor aberto na bancada ao centro (cole sua SQL e levante no elevador) e a ordem de serviço em papel à direita, com medidor de ganho e as fichas de cada OS penduradas abaixo.

API JSON (só localhost):

- `GET /api/health` → `{"ok":true,"agente":"ara782","porta":7820}`
- `GET /api/demo` → relatório completo da demo
- `POST /api/otimizar` com `{"sql":"SELECT ..."}` (ou o JSON de consultas/tabelas) → ordens de serviço

## Testes

```bash
make test    # python3 -m unittest discover -s tests -v
make check   # testes + gráfico byte a byte + demo + exemplo
```

## Privacidade

Tudo roda localmente: sem rede externa, sem CDN, sem telemetria e sem dependências. O servidor escuta só em `127.0.0.1:7820` e suas consultas nunca saem da máquina.

## Licença

MIT © 2026 allyxzs. Família ARA 7xx — Engenharia & Qualidade.
