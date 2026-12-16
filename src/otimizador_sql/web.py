"""Oficina mecânica: painel perfurado de ferramentas à esquerda, motor
aberto na bancada ao centro, ordem de serviço em papel e medidor de
ganho à direita. Layout/material próprios — concreto, metal, papel."""
import html

from .core import SQL_DEMO, relatorio_demo

_FERRAMENTAS = [
    ("SELECT *", "chave de boca"), ("função na coluna", "soquete"),
    ("LIKE '%…'", "lanterna"), ("N+1", "elevador"),
    ("sem WHERE", "freio de mão"), ("sem LIMIT", "limitador"),
    ("OR entre colunas", "chave cruzada"),
]


def _motor_svg():
    pistons = "".join(
        f'<rect x="{86 + i * 62}" y="{58 + (18 if i % 2 else 0)}" width="40" height="34" '
        f'rx="5" fill="#8d99ae" stroke="#2b2d42" stroke-width="3"/>'
        f'<rect x="{100 + i * 62}" y="{92 + (18 if i % 2 else 0)}" width="12" height="42" fill="#5c677d"/>'
        for i in range(4))
    return f"""<svg viewBox="0 0 380 210" class="motor" role="img" aria-label="motor aberto">
<rect x="60" y="42" width="260" height="104" rx="14" fill="#3a3f4a" stroke="#14161c" stroke-width="5"/>
{pistons}
<circle cx="330" cy="94" r="34" fill="none" stroke="#c1440e" stroke-width="10" stroke-dasharray="12 8"/>
<circle cx="330" cy="94" r="9" fill="#f2e8d5"/>
<rect x="86" y="150" width="208" height="26" rx="8" fill="#23262e" stroke="#14161c" stroke-width="4"/>
<path d="M70 42 q40-30 84-8 M210 34 q50-22 92 8" fill="none" stroke="#c1440e" stroke-width="9" stroke-linecap="round"/>
<text x="190" y="202" text-anchor="middle" class="rotulo-svg">motor aberto: a consulta no elevador</text></svg>"""


def _medidor_svg(ganho):
    angulo = -90 + max(0.0, min(100.0, ganho)) * 1.8
    return f"""<svg viewBox="0 0 220 140" class="medidor" role="img" aria-label="medidor de ganho">
<path d="M20 120 A90 90 0 0 1 200 120" fill="none" stroke="#3a3f4a" stroke-width="16"/>
<path d="M20 120 A90 90 0 0 1 200 120" fill="none" stroke="#2a9d8f" stroke-width="16"
 stroke-dasharray="283" stroke-dashoffset="{283 * (1 - ganho / 100):.0f}"/>
<g id="agulha" style="transform:rotate({angulo:.0f}deg);transform-origin:110px 120px;transition:transform .8s">
<line x1="110" y1="120" x2="110" y2="48" stroke="#c1440e" stroke-width="6" stroke-linecap="round"/></g>
<circle cx="110" cy="120" r="11" fill="#23262e"/>
<text x="110" y="140" text-anchor="middle" class="rotulo-svg" id="ganho-txt">ganho estimado {ganho}%</text></svg>"""


def pagina_html() -> str:
    rel = relatorio_demo()
    ferramentas = "".join(
        f'<div class="ferramenta"><svg viewBox="0 0 40 40"><path d="M26 4a9 9 0 1 0 8 12L14 36l-6-6L28 10a9 9 0 0 0-2-6z" '
        f'fill="#d9d9d9" stroke="#555" stroke-width="2"/></svg><b>{nome}</b><span>{uso}</span></div>'
        for nome, uso in _FERRAMENTAS)
    ordens = []
    for i, r in enumerate(rel["resultados"], 1):
        c = r["custo"]
        probs = "".join(
            f'<li><b>[{p["severidade"]}]</b> {html.escape(p["titulo"])} '
            f'<i>({html.escape(p["ferramenta"])})</i></li>' for p in r["problemas"]) \
            or "<li>motor redondo — nenhum padrão problemático</li>"
        idx = "".join(f"<code>{html.escape(x)}</code>" for x in r["indices_sugeridos"])
        ordens.append(f"""<article class="ficha"><h3>OS {i} · {html.escape(r['tabela'])}
<small>{c['linhas_tabela']} linhas · examina {c['examinadas_antes']} → {c['examinadas_depois']} ·
{c['ms_antes']} ms → {c['ms_depois']} ms ({c['fator']}x)</small></h3>
<p class="antes">{html.escape(r['sql_original'])}</p><ul>{probs}</ul>
<p class="depois">{html.escape(r['sql_reescrito'])}</p>{idx}</article>""")
    return f"""<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ARA 782 — Otimizador SQL · Oficina</title><style>
*{{box-sizing:border-box}}body{{margin:0;color:#f2e8d5;font-family:Georgia,serif;
background:#26221e;background-image:repeating-linear-gradient(0deg,transparent 0 118px,#1c1915 118px 120px),
repeating-linear-gradient(90deg,transparent 0 238px,#1c1915 238px 240px)}}
.placa{{background:#c1440e;border-bottom:8px solid #7a2a08;padding:18px 26px;display:flex;
justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px}}
.placa h1{{margin:0;font-size:34px;letter-spacing:2px;text-transform:uppercase}}
.placa p{{margin:2px 0 0;font-style:italic}}.placa .aberto{{background:#f2e8d5;color:#7a2a08;
padding:6px 14px;border-radius:3px;font-weight:bold;transform:rotate(-2deg)}}
.oficina{{display:grid;grid-template-columns:230px 1fr 300px;gap:18px;max-width:1280px;margin:0 auto;padding:20px}}
@media(max-width:900px){{.oficina{{grid-template-columns:1fr}}}}
.painel{{background:#6b4a2f;background-image:radial-gradient(#3d2a18 2.2px,transparent 2.6px);
background-size:22px 22px;border:6px solid #4a321e;border-radius:6px;padding:14px}}
.painel h2,.bancada h2{{font-size:16px;text-transform:uppercase;letter-spacing:1px;margin:0 0 12px}}
.ferramenta{{background:rgba(242,232,213,.92);color:#33261a;border-radius:4px;padding:7px 9px;
margin:9px 0;display:grid;grid-template-columns:30px 1fr;column-gap:8px;transform:rotate(-.6deg)}}
.ferramenta svg{{width:28px;height:28px;grid-row:span 2}}.ferramenta span{{font-style:italic;color:#7a2a08}}
.bancada{{background:#3a3f4a;border-top:14px solid #8d99ae;border-radius:6px;padding:16px;box-shadow:0 14px 0 #171512}}
.motor{{width:100%;background:#2b2e36;border-radius:6px}}.rotulo-svg{{fill:#b8a888;font:13px monospace}}
textarea{{width:100%;min-height:170px;background:#14161c;color:#a7f3d0;border:2px inset #8d99ae;
font-family:monospace;font-size:14px;padding:12px;border-radius:4px}}
button{{background:#c1440e;color:#fff;border:0;border-bottom:5px solid #7a2a08;padding:12px 24px;
font-size:17px;font-family:Georgia,serif;cursor:pointer;border-radius:4px}}button:active{{transform:translateY(3px)}}
.ordem{{background:#f7efdb;color:#33261a;padding:18px 18px 14px;border-radius:2px;position:relative;
box-shadow:4px 6px 0 rgba(0,0,0,.45);transform:rotate(.7deg)}}
.ordem::before{{content:"";position:absolute;top:-12px;left:50%;width:90px;height:24px;margin-left:-45px;
background:#8d99ae;border:3px solid #5c677d;border-radius:6px}}
.ordem h2{{margin:8px 0;border-bottom:2px dashed #b8a888;padding-bottom:8px;text-transform:uppercase}}
.ordem table{{width:100%;border-collapse:collapse;font-family:monospace;font-size:14px}}
.ordem td{{padding:6px 2px;border-bottom:1px dotted #b8a888}}.ordem td:last-child{{text-align:right;font-weight:bold}}
.medidor{{width:100%}}.medidor .rotulo-svg{{fill:#7a2a08;font-weight:bold}}
.fichas{{max-width:1280px;margin:0 auto;padding:0 20px 30px;display:grid;
grid-template-columns:repeat(auto-fit,minmax(360px,1fr));gap:16px}}
.ficha{{background:#f7efdb;color:#33261a;border-left:10px solid #c1440e;padding:14px 18px;border-radius:3px}}
.ficha h3{{margin:0 0 8px}}.ficha small{{display:block;font-weight:normal;color:#7a2a08;font-family:monospace}}
.ficha p,.ficha code{{font-family:monospace;font-size:13px;word-break:break-word}}
.antes{{color:#8a3324;text-decoration:line-through dotted}}.depois{{color:#14532d;font-weight:bold}}
.ficha code{{display:block;background:#efe3c8;padding:6px;margin-top:6px}}
pre{{background:#14161c;color:#a7f3d0;padding:14px;border-radius:4px;overflow-x:auto;white-space:pre-wrap}}
footer{{text-align:center;color:#b8a888;padding:18px;font-style:italic}}
</style></head><body>
<header class="placa"><div><h1>Oficina ARA 782 · Otimizador SQL</h1>
<p>Consultas reescritas e índices com prova — motor aberto, peça por peça.</p></div>
<span class="aberto">ABERTO · só 127.0.0.1:7820</span></header>
<main class="oficina">
<aside class="painel"><h2>Painel de ferramentas</h2>{ferramentas}</aside>
<section class="bancada"><h2>Bancada — cole a consulta que está batendo pino</h2>
{_motor_svg()}
<textarea id="sql">{html.escape(SQL_DEMO)}</textarea>
<p><button id="btn">Levantar no elevador e otimizar</button></p>
<pre id="saida">A ordem de serviço da demo está pendurada abaixo. Cole seu SQL e aperte o botão.</pre></section>
<aside class="ordem"><h2>Ordem de serviço</h2><table>
<tr><td>consultas</td><td id="os-consultas">{rel['consultas_analisadas']}</td></tr>
<tr><td>problemas achados</td><td id="os-problemas">{rel['problemas_total']}</td></tr>
<tr><td>tempo antes (modelo)</td><td id="os-antes">{rel['ms_antes_total']} ms</td></tr>
<tr><td>tempo depois</td><td id="os-depois">{rel['ms_depois_total']} ms</td></tr></table>
{_medidor_svg(rel['ganho_pct_total'])}
<p>Estimativa por modelo simples e determinístico. Confirme com
<code>EXPLAIN ANALYZE</code> antes de rodar em produção.</p></aside>
</main>
<section class="fichas">{''.join(ordens)}</section>
<footer>ARA 782 · nenhuma consulta sai da máquina · sem rede, sem telemetria</footer>
<script>
document.getElementById('btn').onclick=async()=>{{
 const r=await fetch('/api/otimizar',{{method:'POST',headers:{{'Content-Type':'application/json'}},
  body:JSON.stringify({{sql:document.getElementById('sql').value}})}});
 const d=await r.json();
 document.getElementById('os-consultas').textContent=d.consultas_analisadas;
 document.getElementById('os-problemas').textContent=d.problemas_total;
 document.getElementById('os-antes').textContent=d.ms_antes_total+' ms';
 document.getElementById('os-depois').textContent=d.ms_depois_total+' ms';
 document.getElementById('ganho-txt').textContent='ganho estimado '+d.ganho_pct_total+'%';
 document.getElementById('agulha').style.transform='rotate('+(-90+d.ganho_pct_total*1.8)+'deg)';
 document.getElementById('saida').textContent=d.resultados.map((x,i)=>
  'OS '+(i+1)+' '+x.tabela+': '+x.custo.ms_antes+' ms -> '+x.custo.ms_depois+' ms ('+x.custo.fator+'x)\\n'+
  x.problemas.map(p=>'  ['+p.severidade+'] '+p.titulo).join('\\n')+'\\n  '+x.sql_reescrito+'\\n'+
  x.indices_sugeridos.map(s=>'  '+s).join('\\n')).join('\\n\\n');
}};
</script></body></html>"""
