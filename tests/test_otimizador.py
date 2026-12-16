import json
import os
import sys
import threading
import unittest
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from otimizador_sql.core import SQL_DEMO, analisar, analisar_consulta, grafico_svg, relatorio_demo
from otimizador_sql.server import criar_servidor

RAIZ = os.path.join(os.path.dirname(__file__), "..")


def codigos(sql):
    return [p["codigo"] for p in analisar_consulta(sql)["problemas"]]


class TestDeteccao(unittest.TestCase):
    def test_select_estrela_e_reescrita_com_esquema(self):
        r = analisar_consulta("SELECT * FROM pedidos WHERE cliente_id = 42")
        self.assertIn("select_estrela", [p["codigo"] for p in r["problemas"]])
        self.assertIn("SELECT id, cliente_id, status, total, criado_em", r["sql_reescrito"])
        self.assertIn("idx_pedidos_cliente_id", r["indices_sugeridos"][0])

    def test_funcao_data_vira_faixa(self):
        r = analisar_consulta(
            "SELECT id FROM pedidos WHERE DATE(criado_em) = '2026-12-15'")
        self.assertIn("funcao_em_coluna", [p["codigo"] for p in r["problemas"]])
        self.assertIn("criado_em >= '2026-12-15' AND criado_em < '2026-12-16'",
                      r["sql_reescrito"])
        self.assertLess(r["custo"]["examinadas_depois"], r["custo"]["examinadas_antes"])

    def test_upper_e_year(self):
        r = analisar_consulta("SELECT id FROM clientes WHERE UPPER(nome) = 'ANA SOUZA'")
        self.assertIn("nome = 'Ana Souza'", r["sql_reescrito"])
        r = analisar_consulta("SELECT id FROM pedidos WHERE YEAR(criado_em) = 2026")
        self.assertIn("criado_em >= '2026-01-01' AND criado_em < '2027-01-01'",
                      r["sql_reescrito"])

    def test_like_curanga_sugere_trigram(self):
        r = analisar_consulta("SELECT id FROM produtos WHERE nome LIKE '%teclado%'")
        self.assertIn("like_curanga_inicial", [p["codigo"] for p in r["problemas"]])
        self.assertTrue(any("gin_trgm_ops" in i for i in r["indices_sugeridos"]))

    def test_sem_where_e_sem_limit(self):
        c = codigos("SELECT id FROM itens_pedido")
        self.assertIn("sem_where", c)
        self.assertIn("sem_limit", c)
        r = analisar_consulta("SELECT id FROM itens_pedido")
        self.assertTrue(r["sql_reescrito"].endswith("LIMIT 100;"))
        self.assertEqual(r["custo"]["examinadas_depois"], 100)

    def test_or_entre_colunas_vira_union_e_dois_indices(self):
        r = analisar_consulta(
            "SELECT id FROM clientes WHERE cidade = 'Curitiba' OR email = 'a@b.c'")
        self.assertIn("or_entre_colunas", [p["codigo"] for p in r["problemas"]])
        self.assertIn(" UNION ", r["sql_reescrito"])
        self.assertEqual(len(r["indices_sugeridos"]), 2)

    def test_or_mesma_coluna_vira_in(self):
        r = analisar_consulta(
            "SELECT id FROM pedidos WHERE status = 'pago' OR status = 'enviado'")
        self.assertIn("status IN ('pago', 'enviado')", r["sql_reescrito"])
        self.assertNotIn("or_entre_colunas", [p["codigo"] for p in r["problemas"]])

    def test_n_mais_1_agrupa(self):
        rel = analisar("\n".join(
            f"SELECT id, nome FROM clientes WHERE id = {i};" for i in range(1, 6)))
        self.assertEqual(rel["consultas_analisadas"], 5)
        self.assertEqual(rel["ordens_de_servico"], 1)
        r = rel["resultados"][0]
        self.assertEqual(r["repeticoes"], 5)
        self.assertIn("n_mais_1", [p["codigo"] for p in r["problemas"]])
        self.assertIn("id IN", r["sql_reescrito"])

    def test_consulta_saudavel_sem_problemas(self):
        r = analisar_consulta(
            "SELECT id, total FROM pedidos WHERE cliente_id = 42 LIMIT 20")
        self.assertEqual(r["problemas"], [])
        self.assertLessEqual(r["custo"]["ganho_pct"], 99.9)

    def test_entrada_json_com_linhas_tabela(self):
        rel = analisar(json.dumps({
            "consultas": ["SELECT * FROM minha_tabela WHERE dono_id = 7"],
            "linhas_tabela": {"minha_tabela": 5000}}))
        r = rel["resultados"][0]
        self.assertEqual(r["custo"]["linhas_tabela"], 5000)
        self.assertIn("TODO: liste só as colunas usadas", r["sql_reescrito"])

    def test_vazio(self):
        rel = analisar("")
        self.assertEqual(rel["consultas_analisadas"], 0)
        self.assertEqual(rel["ms_antes_total"], 0)


class TestDemoEGrafico(unittest.TestCase):
    def test_demo_totais(self):
        rel = relatorio_demo()
        self.assertEqual(rel["consultas_analisadas"], 10)
        self.assertEqual(rel["ordens_de_servico"], 7)
        self.assertEqual(rel["problemas_total"], 14)
        self.assertEqual(rel["ms_antes_total"], 8760.77)
        self.assertEqual(rel["ms_depois_total"], 2.85)
        self.assertEqual(rel["ganho_pct_total"], 99.9)

    def test_demo_igual_exemplo(self):
        with open(os.path.join(RAIZ, "exemplo", "consultas.sql"), encoding="utf-8") as f:
            self.assertEqual(f.read(), SQL_DEMO)

    def test_grafico_deterministico_e_asset(self):
        self.assertEqual(grafico_svg(), grafico_svg())
        with open(os.path.join(RAIZ, "assets", "grafico.svg"), encoding="utf-8") as f:
            self.assertEqual(f.read(), grafico_svg())


class TestServidor(unittest.TestCase):
    def test_health_demo_otimizar_pagina(self):
        srv = criar_servidor(0)
        porta = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{porta}/api/health") as r:
                self.assertEqual(json.load(r),
                                 {"ok": True, "agente": "ara782", "porta": 7820})
            with urllib.request.urlopen(f"http://127.0.0.1:{porta}/api/demo") as r:
                self.assertEqual(json.load(r)["problemas_total"], 14)
            req = urllib.request.Request(
                f"http://127.0.0.1:{porta}/api/otimizar",
                data=json.dumps(
                    {"sql": "SELECT * FROM produtos WHERE nome LIKE '%mouse%'"}).encode(),
                headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req) as r:
                dados = json.load(r)
            cod = [p["codigo"] for p in dados["resultados"][0]["problemas"]]
            self.assertIn("like_curanga_inicial", cod)
            with urllib.request.urlopen(f"http://127.0.0.1:{porta}/") as r:
                pagina = r.read().decode()
            self.assertIn("Oficina ARA 782", pagina)
            self.assertIn("Ordem de serviço", pagina)
            self.assertIn("Painel de ferramentas", pagina)
        finally:
            srv.shutdown()


if __name__ == "__main__":
    unittest.main()
