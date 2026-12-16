# Changelog

## 1.0.0 — 2026-12-15

- Detector de padrões SQL: SELECT *, função em coluna, LIKE com curinga
  inicial, N+1, sem WHERE, sem LIMIT, OR entre colunas e desigualdade.
- Reescrita automática (faixas sargáveis, UNION, IN, LIMIT), sugestão de
  CREATE INDEX (incl. trigram) e prova numérica antes×depois por modelo
  determinístico documentado.
- Oficina mecânica web em 127.0.0.1:7820, CLI e API JSON.
