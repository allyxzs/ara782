"""ARA 782 — Otimizador SQL: núcleo local e determinístico.

Analisa consultas SQL (texto ou JSON), detecta padrões que impedem o uso
de índice, reescreve a consulta, sugere CREATE INDEX e estima o ganho
com um modelo de custo simples e documentado — a "prova" numérica:

- linhas da tabela: mapa conhecido ou 100.000 por padrão (ajustável no JSON);
- antes: sem índice aproveitável, examina a tabela inteira (full scan);
  com igualdade simples em coluna, examina 2% (índice presumido);
- depois: com a reescrita + índice sugerido, examina só as linhas que
  casam (seletividade estimada por predicado) + log2(linhas) da descida
  na B-tree;
- tempo estimado: 0,004 ms por linha examinada + 0,05 ms fixos por consulta.
  SELECT * multiplica o custo por 2,5 (lê e transfere colunas à toa).

É uma estimativa para priorizar o conserto, não um EXPLAIN do seu banco:
confira sempre com EXPLAIN ANALYZE em ambiente de teste.
"""
import json
import math
import re
from datetime import date, timedelta

DATA_REFERENCIA = "2026-12-15"

ESQUEMA = {
    "pedidos": ["id", "cliente_id", "status", "total", "criado_em"],
    "clientes": ["id", "nome", "email", "cidade"],
    "itens_pedido": ["id", "pedido_id", "produto_id", "quantidade", "preco"],
    "produtos": ["id", "nome", "preco", "estoque"],
}
LINHAS_PADRAO = {"pedidos": 240000, "clientes": 60000,
                 "itens_pedido": 720000, "produtos": 18000}
LINHAS_DESCONHECIDA = 100000
MS_POR_LINHA = 0.004
MS_FIXO = 0.05

SQL_DEMO = """-- Oficina ARA 782 · consultas de exemplo (dados fictícios, 2026-12-15)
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
"""

_FERRAMENTA = {
    "select_estrela": "chave de boca",
    "funcao_em_coluna": "soquete",
    "like_curanga_inicial": "lanterna de inspeção",
    "n_mais_1": "elevador hidráulico",
    "sem_where": "freio de mão",
    "sem_limit": "limitador de giro",
    "or_entre_colunas": "chave cruzada",
    "desigualdade": "torquímetro",
}


def dividir_consultas(texto):
    """Aceita SQL puro ou JSON {"consultas": [...], "linhas_tabela": {...}}."""
    texto = (texto or "").strip()
    if not texto:
        return [], {}
    if texto.startswith("{") or texto.startswith("["):
        dados = json.loads(texto)
        if isinstance(dados, list):
            return [str(c) for c in dados], {}
        consultas = dados.get("consultas") or dados.get("queries") or []
        linhas = dados.get("linhas_tabela") or dados.get("rows") or {}
        return [str(c) for c in consultas], {str(k).lower(): int(v) for k, v in linhas.items()}
    sem_comentario = re.sub(r"--[^\n]*", "", texto)
    return [c.strip() for c in sem_comentario.split(";") if c.strip()], {}


def _tabela(sql):
    m = re.search(r"\bFROM\s+([A-Za-z_][\w.]*)", sql, re.I)
    if not m:
        m = re.search(r"\b(?:UPDATE|DELETE\s+FROM|INTO)\s+([A-Za-z_][\w.]*)", sql, re.I)
    return m.group(1).split(".")[-1].lower() if m else "tabela"


def _where(sql):
    m = re.search(r"\bWHERE\b(.*?)(?:\bGROUP\s+BY\b|\bORDER\s+BY\b|\bLIMIT\b|$)",
                  sql, re.I | re.S)
    return m.group(1).strip() if m else ""


def _colunas_igualdade(where):
    cols = []
    for m in re.finditer(r"(?<![\w.])([A-Za-z_][\w.]*)\s*=\s*(?:'[^']*'|\d+(?:\.\d+)?|\?)", where):
        col = m.group(1).split(".")[-1].lower()
        if col not in cols:
            cols.append(col)
    return cols


def _normalizar(sql):
    s = re.sub(r"'[^']*'", "?", sql)
    s = re.sub(r"\b\d+(?:\.\d+)?\b", "?", s)
    return re.sub(r"\s+", " ", s.strip().rstrip(";")).upper()


def _problema(codigo, titulo, detalhe, severidade):
    return {"codigo": codigo, "titulo": titulo, "detalhe": detalhe,
            "severidade": severidade, "ferramenta": _FERRAMENTA[codigo]}


def _reescrever(sql, tabela, codigos):
    s = sql.strip().rstrip(";")
    # SELECT * -> colunas conhecidas do esquema (ou aviso honesto)
    if "select_estrela" in codigos:
        cols = ESQUEMA.get(tabela)
        troca = ", ".join(cols) if cols else "id /* TODO: liste só as colunas usadas */"
        s = re.sub(r"\bSELECT\s+\*", f"SELECT {troca}", s, count=1, flags=re.I)
    # DATE(col) = 'AAAA-MM-DD' -> faixa sargável [dia, dia+1)
    def _data(m):
        col, dia = m.group(1), m.group(2)
        try:
            seguinte = (date.fromisoformat(dia) + timedelta(days=1)).isoformat()
        except ValueError:
            return m.group(0)
        return f"{col} >= '{dia}' AND {col} < '{seguinte}'"
    s = re.sub(r"\bDATE\s*\(\s*([A-Za-z_][\w.]*)\s*\)\s*=\s*'(\d{4}-\d{2}-\d{2})'",
               _data, s, flags=re.I)
    # YEAR(col) = AAAA -> faixa do ano
    s = re.sub(r"\bYEAR\s*\(\s*([A-Za-z_][\w.]*)\s*\)\s*=\s*(\d{4})",
               lambda m: f"{m.group(1)} >= '{m.group(2)}-01-01' AND "
                         f"{m.group(1)} < '{int(m.group(2)) + 1}-01-01'",
               s, flags=re.I)
    # UPPER/LOWER/TRIM(col) = 'X' -> col = 'x' (collation case-insensitive)
    def _caixa(m):
        valor = m.group(3)
        return f"{m.group(2)} = '{valor.title() if m.group(1).upper() == 'UPPER' else valor}'"
    s = re.sub(r"\b(UPPER|LOWER|TRIM)\s*\(\s*([A-Za-z_][\w.]*)\s*\)\s*=\s*'([^']*)'",
               _caixa, s, flags=re.I)
    # OR na mesma coluna -> IN (...)
    def _or_in(m):
        col, valores = m.group(1), re.findall(r"'[^']*'|\d+(?:\.\d+)?", m.group(0))
        return f"{col} IN ({', '.join(valores)})"
    s = re.sub(r"([A-Za-z_][\w.]*)\s*=\s*(?:'[^']*'|\d+)(?:\s+OR\s+\1\s*=\s*(?:'[^']*'|\d+))+",
               _or_in, s, flags=re.I)
    # OR entre colunas -> UNION (cada ramo usa seu índice)
    if "or_entre_colunas" in codigos and re.search(r"\bOR\b", s, re.I):
        where = _where(s)
        ramos = re.split(r"\s+OR\s+", where, flags=re.I)
        base = re.sub(r"\bWHERE\b.*$", "", s, flags=re.I | re.S).strip()
        resto = re.search(r"\b(?:ORDER\s+BY|LIMIT)\b.*$", s, re.I | re.S)
        sufixo = f" {resto.group(0).strip()}" if resto else ""
        s = " UNION ".join(f"{base} WHERE {r.strip()}" for r in ramos) + sufixo
    if re.match(r"\s*SELECT\b", s, re.I) and not re.search(r"\bLIMIT\b", s, re.I) \
            and not re.search(r"\b(?:COUNT|SUM|AVG|MIN|MAX)\s*\(", s, re.I):
        s += " LIMIT 100"
    return s + ";"


def _indices(sql, tabela, codigos, where):
    indices = []
    cols = _colunas_igualdade(where)
    # colunas dentro de função / LIKE também merecem índice (após reescrita)
    for m in re.finditer(r"\b(?:UPPER|LOWER|DATE|YEAR|MONTH|TRIM|ABS)\s*\(\s*([A-Za-z_][\w.]*)",
                         where, re.I):
        col = m.group(1).split(".")[-1].lower()
        if col not in cols:
            cols.append(col)
    ordem = re.search(r"\bORDER\s+BY\s+([A-Za-z_][\w.]*)", sql, re.I)
    if ordem:
        col = ordem.group(1).split(".")[-1].lower()
        if col not in cols:
            cols.append(col)
    like = re.search(r"([A-Za-z_][\w.]*)\s+LIKE\s+'%", where, re.I)
    if like:
        col = like.group(1).split(".")[-1].lower()
        indices.append(
            f"CREATE INDEX idx_{tabela}_{col}_trgm ON {tabela} USING gin ({col} gin_trgm_ops);"
            "  -- PostgreSQL/pg_trgm; no MySQL: FULLTEXT")
        if col in cols:
            cols.remove(col)
    if "or_entre_colunas" in codigos:
        for col in cols:
            indices.append(f"CREATE INDEX idx_{tabela}_{col} ON {tabela} ({col});")
    elif cols and cols != ["id"]:
        nome = "_".join(cols[:3])
        indices.append(f"CREATE INDEX idx_{tabela}_{nome} ON {tabela} ({', '.join(cols[:3])});")
    return indices


def analisar_consulta(sql, linhas_tabela=None, repeticoes=1):
    linhas_tabela = linhas_tabela or {}
    tabela = _tabela(sql)
    where = _where(sql)
    eh_select = bool(re.match(r"\s*SELECT\b", sql, re.I))
    problemas = []

    if re.search(r"\bSELECT\s+\*", sql, re.I):
        problemas.append(_problema(
            "select_estrela", "SELECT * traz a caixa de ferramentas inteira",
            "Lê e transfere colunas que a tela nem usa e quebra quando o esquema muda; "
            "liste só as colunas necessárias.", "media"))
    for m in re.finditer(r"\b(UPPER|LOWER|DATE|YEAR|MONTH|DAY|TRIM|ABS|CAST)\s*\(\s*([A-Za-z_][\w.]*)",
                         where, re.I):
        problemas.append(_problema(
            "funcao_em_coluna", f"Função {m.group(1).upper()}() sobre a coluna {m.group(2)}",
            "Função sobre a coluna impede o uso do índice comum (full scan); "
            "reescreva como faixa/comparação direta ou crie índice funcional.", "alta"))
    for m in re.finditer(r"([A-Za-z_][\w.]*)\s+LIKE\s+'%([^']*)'", where, re.I):
        problemas.append(_problema(
            "like_curanga_inicial", f"LIKE '%{m.group(2)}' começa com curinga",
            "Curinga no início não usa B-tree; use índice trigram (pg_trgm), "
            "FULLTEXT ou busque pelo prefixo.", "alta"))
    if repeticoes >= 3:
        problemas.append(_problema(
            "n_mais_1", f"Padrão N+1: mesma consulta repetida {repeticoes}x",
            "Uma consulta por item vira centenas de idas ao banco; busque em lote "
            "com IN (...) ou JOIN e monte o mapa em memória.", "alta"))
    if eh_select or re.match(r"\s*(UPDATE|DELETE)\b", sql, re.I):
        if not where and not re.search(r"\b(?:COUNT|SUM|AVG)\s*\(", sql, re.I):
            problemas.append(_problema(
                "sem_where", "Sem WHERE: varre a tabela inteira",
                "Sem filtro, o banco lê todas as linhas; filtre pela coluna do "
                "caso de uso (e confira se era mesmo para trazer tudo).", "alta"))
    if eh_select and not re.search(r"\bLIMIT\b", sql, re.I) \
            and _colunas_igualdade(where) != ["id"] \
            and not re.search(r"\b(?:COUNT|SUM|AVG|MIN|MAX)\s*\(", sql, re.I):
        problemas.append(_problema(
            "sem_limit", "Sem LIMIT: resultado sem teto",
            "Se a tabela crescer, a resposta cresce junto; pagine com LIMIT "
            "(e ORDER BY estável) ou keyset pagination.", "baixa"))
    if re.search(r"\bOR\b", where, re.I):
        cols_or = []
        for ramo in re.split(r"\s+OR\s+", where, flags=re.I):
            cols_or += _colunas_igualdade(ramo)
        if len(set(cols_or)) >= 2:
            problemas.append(_problema(
                "or_entre_colunas", "OR entre colunas diferentes",
                f"OR em {', '.join(sorted(set(cols_or)))} costuma derrubar o índice; "
                "separe em UNION (cada ramo com seu índice) ou índice composto.", "media"))
    if re.search(r"(?:<>|!=)", where):
        problemas.append(_problema(
            "desigualdade", "Desigualdade (<> / !=) no filtro",
            "Desigualdade raramente usa índice; prefira filtrar pelo conjunto "
            "positivo (IN / faixa) quando possível.", "baixa"))

    codigos = [p["codigo"] for p in problemas]
    reescrita = _reescrever(sql, tabela, codigos)
    if repeticoes >= 3:
        col = (_colunas_igualdade(where) or ["id"])[0]
        base = re.sub(r"\bWHERE\b.*$", "", reescrita.rstrip(";"), flags=re.I | re.S).strip()
        reescrita = f"{base} WHERE {col} IN (/* ids do lote */ 1, 2, 3, 4);"
    indices = _indices(sql, tabela, codigos, where)

    # ---- modelo de custo (prova numérica) ----
    linhas = int(linhas_tabela.get(tabela, LINHAS_PADRAO.get(tabela, LINHAS_DESCONHECIDA)))
    igualdades = _colunas_igualdade(where)
    seletividade = 1.0
    for _ in igualdades:
        seletividade *= 0.02
    # igualdade dentro de função (UPPER(nome)='X') casa poucas linhas,
    # só não usa o índice antes da reescrita
    for m in re.finditer(r"\b(UPPER|LOWER|TRIM|ABS)\s*\([^)]*\)\s*=", where, re.I):
        seletividade *= 0.02
    if re.search(r"\b(?:DATE|YEAR|MONTH)\s*\(", where, re.I):
        seletividade *= 0.10
    if re.search(r"\bLIKE\s+'[^%]", where, re.I):
        seletividade *= 0.05
    if re.search(r"\bLIKE\s+'%", where, re.I):
        seletividade *= 0.10
    if re.search(r"[<>]=?", where):
        seletividade *= 0.25
    casam = max(1, round(linhas * seletividade)) if where else linhas
    if igualdades == ["id"]:
        casam = max(1, repeticoes)  # chave primária: uma linha por busca
    if "sem_limit" not in codigos and re.search(r"\bLIMIT\s+(\d+)", sql, re.I):
        casam = min(casam, int(re.search(r"\bLIMIT\s+(\d+)", sql, re.I).group(1)))

    bloqueia_indice = any(c in codigos for c in
                          ("funcao_em_coluna", "like_curanga_inicial",
                           "or_entre_colunas", "sem_where"))
    if igualdades == ["id"]:
        examinadas_antes = 1 + max(1, round(math.log2(max(linhas, 2))))
    elif bloqueia_indice or not where:
        examinadas_antes = linhas
    elif igualdades:
        examinadas_antes = max(casam, round(linhas * 0.02))
    else:
        examinadas_antes = linhas
    # depois: índice/reescrita -> só as que casam + descida na árvore;
    # sem WHERE nem LIMIT originais, o LIMIT 100 corta a leitura.
    descida = max(1, round(math.log2(max(linhas, 2))))
    if not where:
        examinadas_depois = min(linhas, 100)
    else:
        examinadas_depois = min(linhas, casam + descida)
    if "sem_limit" in codigos and where:
        # o LIMIT 100 da reescrita, com índice, para de ler cedo
        examinadas_depois = min(examinadas_depois, 100 + descida)
    examinadas_antes *= repeticoes
    examinadas_depois = examinadas_depois  # lote único resolve o N+1
    mult_estrela = 2.5 if "select_estrela" in codigos else 1.0
    ms_antes = round(examinadas_antes * MS_POR_LINHA * mult_estrela + MS_FIXO * repeticoes, 2)
    ms_depois = round(examinadas_depois * MS_POR_LINHA + MS_FIXO, 2)
    ganho = min(99.9, round(100 * (1 - ms_depois / ms_antes), 1)) if ms_antes else 0.0

    return {
        "sql_original": sql.strip().rstrip(";") + ";",
        "tabela": tabela,
        "repeticoes": repeticoes,
        "problemas": problemas,
        "sql_reescrito": reescrita,
        "indices_sugeridos": indices,
        "custo": {
            "linhas_tabela": linhas,
            "linhas_que_casam_estimadas": casam,
            "examinadas_antes": examinadas_antes,
            "examinadas_depois": examinadas_depois,
            "ms_antes": ms_antes,
            "ms_depois": ms_depois,
            "ganho_pct": ganho,
            "fator": round(ms_antes / ms_depois, 1) if ms_depois else 0.0,
        },
    }


def analisar(texto):
    consultas, linhas_tabela = dividir_consultas(texto)
    contagem = {}
    for sql in consultas:
        contagem[_normalizar(sql)] = contagem.get(_normalizar(sql), 0) + 1
    vistos, resultados = set(), []
    for sql in consultas:
        chave = _normalizar(sql)
        if chave in vistos and contagem[chave] >= 3:
            continue  # o grupo N+1 vira uma ordem de serviço só
        vistos.add(chave)
        resultados.append(analisar_consulta(sql, linhas_tabela, contagem[chave]))
    ms_antes = round(sum(r["custo"]["ms_antes"] for r in resultados), 2)
    ms_depois = round(sum(r["custo"]["ms_depois"] for r in resultados), 2)
    return {
        "agente": "ara782",
        "data_referencia": DATA_REFERENCIA,
        "consultas_analisadas": len(consultas),
        "ordens_de_servico": len(resultados),
        "problemas_total": sum(len(r["problemas"]) for r in resultados),
        "ms_antes_total": ms_antes,
        "ms_depois_total": ms_depois,
        "ganho_pct_total": min(99.9, round(100 * (1 - ms_depois / ms_antes), 1)) if ms_antes else 0.0,
        "resultados": resultados,
        "nota": "Estimativa por modelo simples (ver docstring); confirme com EXPLAIN ANALYZE.",
    }


def relatorio_demo():
    return analisar(SQL_DEMO)


def resumo_texto(rel):
    linhas = [
        f"Oficina ARA 782 · Otimizador SQL · {rel['consultas_analisadas']} consultas, "
        f"{rel['ordens_de_servico']} ordens de serviço, {rel['problemas_total']} problemas",
        f"Prova (modelo): {rel['ms_antes_total']} ms -> {rel['ms_depois_total']} ms "
        f"(ganho estimado de {rel['ganho_pct_total']}%)",
    ]
    for i, r in enumerate(rel["resultados"], 1):
        c = r["custo"]
        linhas.append(f"\nOS {i} · {r['tabela']} ({c['linhas_tabela']} linhas)"
                      + (f" · repetida {r['repeticoes']}x" if r["repeticoes"] >= 3 else ""))
        linhas.append(f"  antes : {r['sql_original']}")
        for p in r["problemas"]:
            linhas.append(f"  [{p['severidade']}] {p['titulo']} ({p['ferramenta']})")
        if not r["problemas"]:
            linhas.append("  motor redondo: nenhum padrão problemático detectado")
        linhas.append(f"  depois: {r['sql_reescrito']}")
        for idx in r["indices_sugeridos"]:
            linhas.append(f"  índice: {idx}")
        linhas.append(f"  prova : examina {c['examinadas_antes']} -> {c['examinadas_depois']} linhas · "
                      f"{c['ms_antes']} ms -> {c['ms_depois']} ms ({c['fator']}x, -{c['ganho_pct']}%)")
    linhas.append(f"\n{rel['nota']}")
    return "\n".join(linhas) + "\n"


def grafico_svg(rel=None):
    rel = rel or relatorio_demo()
    itens = rel["resultados"]
    largura, altura = 860, 120 + 54 * len(itens)
    partes = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{largura}" height="{altura}" '
        f'viewBox="0 0 {largura} {altura}">',
        f'<rect width="{largura}" height="{altura}" fill="#23201c"/>',
        '<text x="430" y="38" text-anchor="middle" font-family="monospace" font-size="22" '
        'fill="#f2e8d5">ARA 782 · linhas examinadas antes × depois (escala log)</text>',
        '<rect x="250" y="52" width="18" height="12" fill="#c1440e"/>'
        '<text x="274" y="63" font-family="monospace" font-size="13" fill="#f2e8d5">antes</text>',
        '<rect x="350" y="52" width="18" height="12" fill="#2a9d8f"/>'
        '<text x="374" y="63" font-family="monospace" font-size="13" fill="#f2e8d5">depois</text>',
    ]
    maximo = max([r["custo"]["examinadas_antes"] for r in itens] + [10])
    escala = 430 / math.log10(maximo + 1)
    for i, r in enumerate(itens):
        y = 92 + i * 54
        c = r["custo"]
        rotulo = f"OS{i + 1} {r['tabela']}"
        partes.append(f'<text x="240" y="{y + 16}" text-anchor="end" font-family="monospace" '
                      f'font-size="13" fill="#f2e8d5">{rotulo}</text>')
        for j, (valor, cor) in enumerate(((c["examinadas_antes"], "#c1440e"),
                                          (c["examinadas_depois"], "#2a9d8f"))):
            w = max(3, round(math.log10(valor + 1) * escala))
            partes.append(f'<rect x="250" y="{y + j * 20}" width="{w}" height="15" fill="{cor}"/>')
            partes.append(f'<text x="{258 + w}" y="{y + j * 20 + 12}" font-family="monospace" '
                          f'font-size="12" fill="#f2e8d5">{valor}</text>')
    partes.append(f'<text x="430" y="{altura - 14}" text-anchor="middle" font-family="monospace" '
                  f'font-size="12" fill="#b8a888">ganho total estimado {rel["ganho_pct_total"]}% '
                  f'({rel["ms_antes_total"]} ms → {rel["ms_depois_total"]} ms) · modelo local</text>')
    partes.append("</svg>")
    return "\n".join(partes) + "\n"
