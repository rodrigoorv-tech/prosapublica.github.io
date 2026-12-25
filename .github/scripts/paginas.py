"""Gera as páginas que o Google e o WhatsApp conseguem ler.

A página inicial monta as listas com JavaScript, e o robô de busca vê pouco dela.
Este script cria páginas prontas em HTML a partir de dados/youtube.json:

- programas/<nome-da-entrevista>/index.html, uma para cada entrevista do YouTube,
  com o vídeo, a data, o texto da descrição e a imagem de prévia para o WhatsApp;
- programas/index.html, com todas as entrevistas;
- fiscalizacao/, com cada pauta fiscalizada, seus documentos e encaminhamentos,
  a partir de dados/fiscalizacao.json;
- midia-kit/, a página para quem quer apoiar o programa, a partir de dados/midiakit.json;
- sitemap.xml e robots.txt, para o Google achar tudo.

O endereço de cada entrevista é criado uma vez e guardado em dados/paginas.json,
para não mudar se o título do vídeo for editado depois. Nesse arquivo também dá
para escrever, à mão, um resumo próprio para uma entrevista, em "resumos":
{"ID_DO_VIDEO": "texto"}. O resumo aparece no lugar da descrição do YouTube.
"""
import html, json, os, re, shutil, unicodedata
from datetime import datetime, timezone, timedelta

SITE = "https://prosapublica.com.br"
YT = "dados/youtube.json"
MAPA = "dados/paginas.json"
PASTA = "programas"
FISC = "dados/fiscalizacao.json"
KIT = "dados/midiakit.json"
AUD = "dados/audiencia.json"
GA = "G-BEKKZ7PJBT"
CANAL = "https://whatsapp.com/channel/0029Vb9p6kCJENxznOWoCd0M"
BRT = timezone(timedelta(hours=-3))
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
         "agosto", "setembro", "outubro", "novembro", "dezembro"]

e = lambda t: html.escape(t or "", quote=True)


def limpa(titulo):
    return re.sub(r"\s*\|\s*Prosa Pública\s*$", "", titulo or "").strip()


def slug(texto):
    t = unicodedata.normalize("NFKD", limpa(texto)).encode("ascii", "ignore").decode().lower()
    t = re.sub(r"[^a-z0-9]+", "-", t).strip("-")
    if len(t) > 70:
        t = t[:70].rsplit("-", 1)[0]
    return t or "entrevista"


def quando(iso):
    try:
        return datetime.fromisoformat((iso or "").replace("Z", "+00:00")).astimezone(BRT)
    except Exception:
        return None


def data_br(iso):
    d = quando(iso)
    return "%d de %s de %d" % (d.day, MESES[d.month - 1], d.year) if d else ""


def paragrafos(texto):
    """Descrição do YouTube em parágrafos, com links clicáveis."""
    out = []
    for bloco in re.split(r"\n\s*\n", (texto or "").strip()):
        if not bloco.strip():
            continue
        partes = []
        for pedaco in re.split(r"(https?://\S+)", bloco):
            if re.match(r"https?://", pedaco):
                partes.append('<a href="%s" rel="noopener nofollow" target="_blank">%s</a>' % (e(pedaco), e(pedaco)))
            else:
                partes.append(e(pedaco).replace("\n", "<br>"))
        out.append("<p>" + "".join(partes) + "</p>")
    return "\n".join(out)


def resumo_curto(texto, limite=155):
    t = re.sub(r"https?://\S+|#\w+", "", texto or "")
    t = re.sub(r"\s+", " ", t).strip()
    if len(t) <= limite:
        return t
    return t[:limite].rsplit(" ", 1)[0].rstrip(".,;:") + "…"


ESTILO = """
:root{--cerrado:#12372A;--cerrado-2:#1E4A39;--ipe:#F5B700;--terra:#C2462B;
--bg:#FFFFFF;--surface:#F4F2EC;--fg:#16201B;--muted:#4E5A53;--line:#DEDACF;--on-dark-muted:#CFDDD5;
--display:'Bricolage Grotesque','Arial Black',system-ui,sans-serif;--body:'Work Sans',system-ui,-apple-system,'Segoe UI',sans-serif}
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){--bg:#0E1713;--surface:#16231D;--fg:#ECEFEA;--muted:#A9B8AF;--line:#2A3A32;color-scheme:dark}}
:root[data-theme="dark"]{--bg:#0E1713;--surface:#16231D;--fg:#ECEFEA;--muted:#A9B8AF;--line:#2A3A32;color-scheme:dark}
body{margin:0;background:var(--bg);color:var(--fg);font-family:var(--body);font-size:1.0625rem;line-height:1.6}
.wrap{max-width:52rem;margin:0 auto;padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px))}
a{color:inherit}
:focus-visible{outline:3px solid var(--ipe);outline-offset:3px;border-radius:6px}
header.top{background:var(--cerrado);color:#fff}
header.top .wrap{display:flex;align-items:center;justify-content:space-between;gap:16px;flex-wrap:wrap;padding-block:18px}
.brand{text-decoration:none;font-family:var(--display);font-weight:800;font-size:1.25rem;line-height:.95}
.brand span{color:var(--ipe);display:block}
header.top nav{display:flex;gap:18px;flex-wrap:wrap;font-weight:500}
header.top nav a{text-decoration:none;color:var(--on-dark-muted)}header.top nav a:hover{color:#fff}
main .wrap{padding-block:clamp(32px,6vw,64px)}
.eyebrow{font-size:.8rem;font-weight:600;letter-spacing:.12em;text-transform:uppercase;color:var(--muted);margin:0 0 12px}
h1,h2{font-family:var(--display);line-height:1.08;margin:0;text-wrap:balance}
h1{font-size:clamp(1.8rem,4.6vw,2.8rem);font-weight:800;letter-spacing:-.015em}
h2{font-size:clamp(1.4rem,3vw,1.9rem);font-weight:800;margin-top:56px}
.data{color:var(--muted);margin:12px 0 0}
.video{position:relative;aspect-ratio:16/9;max-width:100%;border-radius:18px;overflow:hidden;background:#000;margin-top:28px}
.video iframe{position:absolute;inset:0;width:100%;height:100%;border:0}
.texto{margin-top:28px;max-width:65ch}.texto p{margin:0 0 1em;overflow-wrap:anywhere}
.acoes{display:flex;flex-wrap:wrap;gap:12px;margin-top:28px}
.btn{display:inline-flex;align-items:center;min-height:48px;padding:0 20px;border-radius:12px;font-weight:600;text-decoration:none;background:var(--cerrado);color:#fff}
.btn.ipe{background:var(--ipe);color:var(--cerrado)}
.btn.ghost{background:transparent;color:var(--fg);border:1px solid var(--line)}
.lista{list-style:none;margin:24px 0 0;padding:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,240px),1fr));gap:18px}
.lista a{display:flex;flex-direction:column;gap:8px;text-decoration:none}
.lista img{width:100%;aspect-ratio:16/9;object-fit:cover;border-radius:14px;background:var(--cerrado);display:block}
.lista b{font-family:var(--display);font-size:1.08rem;line-height:1.2}
.lista small{color:var(--muted)}
.lista .pthumb{display:flex;align-items:flex-end;aspect-ratio:16/9;border-radius:14px;background:var(--terra);color:#fff;font-weight:600;font-size:.9rem;padding:14px;box-sizing:border-box}
.apoio{margin-top:56px;background:var(--surface);border-radius:20px;padding:24px}
.apoio p{margin:8px 0 0;color:var(--muted)}
.canal-wa{display:inline-flex;align-items:center;min-height:48px;padding:0 20px;border-radius:12px;background:#25D366;color:#0B2E1C;font-weight:600;text-decoration:none;margin-top:14px}
.pautas{list-style:none;margin:28px 0 0;padding:0;display:grid;gap:16px}
.pautas a{display:block;text-decoration:none;border:1px solid var(--line);border-radius:18px;padding:20px}
.pautas a:hover{border-color:var(--muted)}
.pautas b{display:block;font-family:var(--display);font-size:1.3rem;line-height:1.15}
.pautas p{margin:8px 0 0;color:var(--muted)}
.tag{display:inline-block;font-size:.78rem;font-weight:600;letter-spacing:.06em;text-transform:uppercase;background:var(--ipe);color:var(--cerrado);padding:4px 10px;border-radius:999px}
.situacao{margin-top:20px;background:var(--surface);border-radius:14px;padding:14px 18px}
.docs,.encs{list-style:none;margin:20px 0 0;padding:0;display:grid;gap:12px}
.docs li,.encs li{border:1px solid var(--line);border-radius:14px;padding:16px 18px}
.docs b,.encs b{display:block;line-height:1.3}
.docs small,.encs small{display:block;color:var(--muted);margin-top:4px}
.encs dl{display:grid;grid-template-columns:max-content 1fr;gap:4px 14px;margin:10px 0 0}
.encs dt{color:var(--muted)}.encs dd{margin:0}
.nums{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,200px),1fr));gap:16px;margin-top:28px}
.nums div{background:var(--cerrado);color:#fff;border-radius:18px;padding:20px}
.nums strong{display:block;font-family:var(--display);font-size:2rem;color:var(--ipe);line-height:1.05}
.nums span{display:block;margin-top:6px;color:var(--on-dark-muted)}
.nums small{display:block;margin-top:8px;font-size:.8rem;color:var(--on-dark-muted);opacity:.85}
.nums small a{color:var(--ipe)}
.pacotes{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,240px),1fr));gap:16px;margin-top:28px}
.pacotes article{border:1px solid var(--line);border-radius:18px;padding:20px;display:flex;flex-direction:column;gap:10px}
.pacotes h3{font-family:var(--display);font-size:1.3rem;margin:0}
.pacotes .valor{font-weight:600}
.pacotes ul{margin:0;padding-left:1.1em;color:var(--muted)}
footer{border-top:1px solid var(--line);color:var(--muted);font-size:.95rem}
footer .wrap{padding-block:28px;display:flex;flex-wrap:wrap;gap:8px 20px}
"""


def cabeca(titulo, descricao, url, imagem, img_w, img_h, tipo="website", extra=""):
    return """<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<script async src="https://www.googletagmanager.com/gtag/js?id={ga}"></script>
<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag('js',new Date());gtag('config','{ga}');</script>
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{t}</title>
<meta name="description" content="{d}">
<link rel="canonical" href="{u}">
<meta name="theme-color" content="#12372A">
<link rel="icon" href="/favicon.ico" sizes="any">
<link rel="apple-touch-icon" href="/media/icone-180.png">
<meta property="og:site_name" content="Prosa Pública">
<meta property="og:locale" content="pt_BR">
<meta property="og:type" content="{tipo}">
<meta property="og:title" content="{t}">
<meta property="og:description" content="{d}">
<meta property="og:url" content="{u}">
<meta property="og:image" content="{img}">
<meta property="og:image:width" content="{w}">
<meta property="og:image:height" content="{h}">
<meta name="twitter:card" content="summary_large_image">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,600;12..96,800&family=Work+Sans:wght@400;500;600&display=swap">
<style>{css}</style>
{extra}
</head>
<body>
<header class="top"><div class="wrap">
  <a class="brand" href="/">Prosa<span>Pública</span></a>
  <nav aria-label="Principal"><a href="/">Ouvir ao vivo</a><a href="/programas/">Entrevistas</a><a href="/fiscalizacao/">Fiscalização</a><a href="/#pauta">Mande sua pauta</a><a href="/midia-kit/">Anuncie</a></nav>
</div></header>
""".format(ga=GA, t=e(titulo), d=e(descricao), u=e(url), img=e(imagem), w=img_w, h=img_h, tipo=tipo, css=ESTILO, extra=extra)


RODAPE = """<footer><div class="wrap">
  <span>Prosa Pública · Jataí, Goiás · Seg a sex, 16h às 18h, na Rádio Jataí Goiás</span>
  <span><a href="https://whatsapp.com/channel/0029Vb9p6kCJENxznOWoCd0M" target="_blank" rel="noopener">Canal no WhatsApp</a> · <a href="https://wa.me/5564992841210" target="_blank" rel="noopener">WhatsApp (64) 99284-1210</a> · <a href="https://www.instagram.com/prosapublica/" target="_blank" rel="noopener">@prosapublica</a> · <a href="https://www.youtube.com/@ProsaPublica" target="_blank" rel="noopener">YouTube</a></span>
</div></footer>
</body>
</html>
"""


def cartao(v, slugs):
    return '<li><a href="/{p}/{s}/"><img loading="lazy" alt="" src="https://i.ytimg.com/vi/{id}/mqdefault.jpg" width="320" height="180"><b>{t}</b><small>{d}</small></a></li>'.format(
        p=PASTA, s=slugs[v["id"]], id=e(v["id"]), t=e(limpa(v["titulo"])), d=e(data_br(v.get("publicado"))))


def cartao_pauta_lista(p):
    return '<li><a href="/fiscalizacao/{id}/"><span class="pthumb">Fiscalização · {tema}</span><b>{t}</b><small>Os documentos para você conferir</small></a></li>'.format(
        id=e(p["id"]), tema=e(p.get("tema")), t=e(p["titulo"]))


def pagina_entrevista(v, slugs, resumos, outros, pauta=None):
    titulo = limpa(v["titulo"])
    s = slugs[v["id"]]
    url = "%s/%s/%s/" % (SITE, PASTA, s)
    texto = resumos.get(v["id"]) or v.get("descricao") or ""
    desc = resumo_curto(texto) or ("Entrevista do Prosa Pública, o programa sobre Jataí na Rádio Jataí Goiás: " + titulo)
    thumb = "https://i.ytimg.com/vi/%s/hqdefault.jpg" % v["id"]
    ld = {
        "@context": "https://schema.org", "@type": "VideoObject",
        "name": titulo, "description": desc,
        "thumbnailUrl": [thumb, "https://i.ytimg.com/vi/%s/maxresdefault.jpg" % v["id"]],
        "uploadDate": v.get("publicado") or None,
        "embedUrl": "https://www.youtube.com/embed/" + v["id"],
        "url": url, "inLanguage": "pt-BR",
        "publisher": {"@type": "Organization", "name": "Prosa Pública", "url": SITE + "/",
                      "logo": {"@type": "ImageObject", "url": SITE + "/media/icone-512.png"}},
    }
    ld = {k: x for k, x in ld.items() if x}
    extra = '<script type="application/ld+json">%s</script>' % json.dumps(ld, ensure_ascii=False).replace("</", "<\\/")
    compartilhar = "https://wa.me/?text=" + re.sub(r"[^A-Za-z0-9\-_.~]", lambda m: "".join("%%%02X" % b for b in m.group(0).encode()), titulo + " " + url)
    corpo = """<main><article class="wrap">
  <p class="eyebrow">Entrevista · Prosa Pública</p>
  <h1>{t}</h1>
  <p class="data"><time datetime="{iso}">{d}</time></p>
  <div class="video"><iframe src="https://www.youtube-nocookie.com/embed/{id}?rel=0" title="{t}" loading="lazy" allow="encrypted-media; picture-in-picture" allowfullscreen></iframe></div>
  <div class="texto">{texto}</div>
  <div class="acoes">
    <a class="btn ipe" href="{zap}" target="_blank" rel="noopener">Mandar no WhatsApp</a>
    <a class="btn" href="/">Ouvir o Prosa ao vivo</a>
    <a class="btn ghost" href="https://www.youtube.com/watch?v={id}" target="_blank" rel="noopener">Ver no YouTube</a>
  </div>
  <aside class="apoio" aria-label="Apoie o programa">
    <b>Tem um assunto da cidade que precisa de resposta?</b>
    <p>Mande sua pauta para o Prosa pelo <a href="https://wa.me/5564992841210" target="_blank" rel="noopener">WhatsApp</a>. Comércios e instituições de Jataí também podem <a href="/midia-kit/">apoiar o programa</a>.</p>
    <a class="canal-wa" href="{canal}" target="_blank" rel="noopener">Siga o Prosa no WhatsApp</a>
  </aside>
  {roda}
  {mais}
</article></main>
""".format(roda=convite_roda(), canal=e(CANAL), t=e(titulo), iso=e(v.get("publicado", "")), d=e(data_br(v.get("publicado"))), id=e(v["id"]),
           texto=paragrafos(texto) or "<p>Entrevista completa do Prosa Pública, o programa sobre Jataí que vai ao ar de segunda a sexta, das 16h às 18h, na Rádio Jataí Goiás.</p>",
           zap=e(compartilhar),
           mais=('<h2>Continue por aqui</h2>\n<ul class="lista">%s%s</ul>\n<p class="acoes"><a class="btn ghost" href="/programas/">Todas as entrevistas</a>%s</p>'
                 % ("".join(cartao(o, slugs) for o in outros[:2]), cartao_pauta_lista(pauta) if pauta else "",
                    '<a class="btn ghost" href="/fiscalizacao/">Todas as pautas</a>' if pauta else "")) if (outros or pauta) else "")
    return cabeca(titulo + " | Prosa Pública", desc, url, thumb, 480, 360, "video.other", extra) + corpo + RODAPE


def pagina_lista(videos, slugs):
    titulo = "Entrevistas do Prosa Pública"
    desc = "Todas as entrevistas do Prosa Pública, o programa sobre Jataí: gente da cidade, decisões da Câmara e da prefeitura, cultura e dinheiro público."
    corpo = """<main><div class="wrap">
  <p class="eyebrow">Assista</p>
  <h1>Todas as entrevistas.</h1>
  <p class="data">Quem passou pelo Prosa, da mais recente para a mais antiga.</p>
  <ul class="lista">{itens}</ul>
</div></main>
""".format(itens="".join(cartao(v, slugs) for v in videos))
    return cabeca(titulo, desc, SITE + "/programas/", SITE + "/media/og-prosa.jpg", 1200, 630) + corpo + RODAPE


def data_curta(iso):
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", iso or "")
    return "%s/%s/%s" % (m.group(3), m.group(2), m.group(1)) if m else ""


def visiveis(lista):
    return [x for x in (lista or []) if x.get("publicar", True)]


def item_doc(d):
    nome = e(d.get("nome"))
    if d.get("link"):
        nome = '<a href="%s" target="_blank" rel="noopener">%s</a>' % (e(d["link"]), nome)
    info = " · ".join(x for x in (e(d.get("orgao")), e(data_curta(d.get("data")))) if x)
    onde = ("Onde conferir: " + e(d["onde"])) if d.get("onde") else ""
    return "<li><b>%s</b>%s%s</li>" % (nome, "<small>%s</small>" % info if info else "", "<small>%s</small>" % onde if onde else "")


def item_enc(x):
    campos = [("Órgão", x.get("orgao")), ("Número", x.get("numero")), ("Data", data_curta(x.get("data"))),
              ("Quem enviou", x.get("autor")), ("Situação", x.get("situacao"))]
    dl = "".join("<dt>%s</dt><dd>%s</dd>" % (k, e(v)) for k, v in campos if v)
    return "<li><b>%s</b><dl>%s</dl></li>" % (e(x.get("tipo")), dl)


def pagina_pauta(p, todas):
    url = "%s/fiscalizacao/%s/" % (SITE, p["id"])
    docs = visiveis(p.get("documentos"))
    encs = visiveis(p.get("encaminhamentos"))
    outras = [o for o in todas if o["id"] != p["id"]][:4]
    corpo = """<main><article class="wrap">
  <p class="eyebrow">Fiscalização · {tema}</p>
  <h1>{t}</h1>
  <div class="texto"><p>{resumo}</p></div>
  {sit}
  <h2>Documentos públicos</h2>
  {docs}
  <h2>O que foi encaminhado</h2>
  {encs}
  <aside class="apoio" aria-label="Mande sua pauta">
    <b>Viu algo que precisa ser conferido?</b>
    <p>Mande sua pauta para o Prosa pelo <a href="https://wa.me/5564992841210" target="_blank" rel="noopener">WhatsApp</a>. A gente lê os documentos e leva ao ar.</p>
    <a class="canal-wa" href="{canal}" target="_blank" rel="noopener">Siga o Prosa no WhatsApp</a>
  </aside>
  {roda}
  {mais}
</article></main>
""".format(roda=convite_roda(), canal=e(CANAL), tema=e(p.get("tema")), t=e(p["titulo"]), resumo=e(p.get("resumo")),
           sit='<p class="situacao"><b>Situação:</b> %s</p>' % e(p["situacao"]) if p.get("situacao") else "",
           docs='<ul class="docs">%s</ul>' % "".join(item_doc(d) for d in docs) if docs else '<p class="data">Os documentos desta pauta ainda vão ser listados aqui.</p>',
           encs='<ul class="encs">%s</ul>' % "".join(item_enc(x) for x in encs) if encs else ('<p class="data">Os encaminhamentos desta pauta ainda vão ser listados aqui.</p>' if p.get("encaminhamentos") else '<p class="data">Nenhum encaminhamento registrado até agora.</p>'),
           mais=('<h2>Outras pautas</h2>\n<ul class="pautas">%s</ul>' % "".join(cartao_pauta(o) for o in outras)) if outras else "")
    return cabeca(p["titulo"] + " | Fiscalização do Prosa Pública", resumo_curto(p.get("resumo")), url,
                  SITE + "/media/og-prosa.jpg", 1200, 630, "article") + corpo + RODAPE


def cartao_pauta(p):
    return '<li><a href="/fiscalizacao/{id}/"><span class="tag">{tema}</span><b>{t}</b><p>{r}</p></a></li>'.format(
        id=e(p["id"]), tema=e(p.get("tema")), t=e(p["titulo"]), r=e(resumo_curto(p.get("resumo"), 140)))


def pagina_fiscalizacao(pautas):
    desc = "As pautas que o Prosa Pública fiscalizou em Jataí, com os documentos públicos para você conferir e os pedidos enviados ao Ministério Público, ao TCM e a outros órgãos."
    corpo = """<main><div class="wrap">
  <p class="eyebrow">Fiscalização</p>
  <h1>Confira você mesmo.</h1>
  <div class="texto"><p>Cada pauta de fiscalização do Prosa tem aqui um resumo, os documentos públicos em que ela se baseia e onde conferir cada um, e os pedidos de informação, representações e denúncias enviados aos órgãos de controle.</p></div>
  <ul class="pautas">{itens}</ul>
  <h2>Onde conferir</h2>
  <ul class="docs">
    <li><b><a href="https://intranet.jatai.go.gov.br/intranet/sistemas/diario-oficial/diario-site.php" target="_blank" rel="noopener">Diário Oficial do Município</a></b><small>Leis, decretos, contratos e licitações da Prefeitura.</small></li>
    <li><b><a href="https://www.jatai.go.leg.br/" target="_blank" rel="noopener">Portal da Câmara de Jataí</a></b><small>Projetos, votações, folha de pagamento e contratos da Câmara.</small></li>
    <li><b><a href="https://pncp.gov.br/" target="_blank" rel="noopener">Portal Nacional de Contratações Públicas</a></b><small>Contratos e licitações de todo o país, com os documentos.</small></li>
    <li><b><a href="https://www.tcm.go.gov.br/" target="_blank" rel="noopener">Tribunal de Contas dos Municípios de Goiás</a></b><small>Processos, denúncias e decisões sobre as contas dos municípios.</small></li>
  </ul>
</div></main>
""".format(itens="".join(cartao_pauta(p) for p in pautas))
    return cabeca("Fiscalização | Prosa Pública", desc, SITE + "/fiscalizacao/", SITE + "/media/og-prosa.jpg", 1200, 630) + corpo + RODAPE


def numero_br(n):
    if isinstance(n, (int, float)) and not isinstance(n, bool):
        return "{:,.0f}".format(n).replace(",", ".")
    return str(n or "")


def cartao_audiencia(x):
    nota = []
    if x.get("publicado"):
        nota.append("publicado em " + data_curta(x["publicado"]))
    if x.get("ate"):
        nota.append("até " + data_curta(x["ate"]))
    elif x.get("lido_em"):
        nota.append("lido em " + data_curta(x["lido_em"]))
    link = ' <a href="%s" target="_blank" rel="noopener">ver</a>' % e(x["link"]) if x.get("link") else ""
    return "<div><strong>%s</strong><span>%s</span>%s</div>" % (
        e(numero_br(x.get("numero"))), e(x.get("rotulo")),
        "<small>%s%s</small>" % (e(" · ".join(nota)), link) if (nota or link) else "")


def roda():
    """Dados da Roda de Prosa. Sem chave Pix no config, devolve vazio e nada aparece no site."""
    try:
        r = json.load(open("dados/config.json", encoding="utf-8")).get("apoio_ouvinte") or {}
    except Exception:
        return {}
    return r if (r.get("chave_pix") or "").strip() else {}


def convite_roda():
    if not roda():
        return ""
    return """<aside class="apoio" aria-label="Roda de Prosa">
    <b>O Prosa pergunta. Você ajuda a continuar perguntando.</b>
    <p>Entre para a Roda de Prosa a partir de R$ 10 por mês e mantenha no ar um jornalismo independente, feito em Jataí.</p>
    <p><a class="btn ipe" href="/apoie/">Entrar para a Roda de Prosa</a></p>
  </aside>"""


def pagina_apoie(r):
    desc = "Entre para a Roda de Prosa: a partir de R$ 10 por mês, você ajuda a manter no ar o jornalismo independente do Prosa Pública, feito em Jataí."
    msg = "Olá! Entrei para a Roda de Prosa e quero receber os avisos."
    zap = "https://wa.me/5564992841210?text=" + re.sub(r"[^A-Za-z0-9\-_.~]", lambda m: "".join("%%%02X" % b for b in m.group(0).encode()), msg)
    niveis = "".join('<article><h3>%s</h3><span class="valor">R$ %s por mês</span><ul>%s</ul></article>' % (
        e(n["nome"]), e(str(n["valor"])), "".join("<li>%s</li>" % e(i) for i in n.get("inclui", []))) for n in r.get("niveis", []))
    receb = "<small>Confira antes de pagar: o nome do recebedor é <b>%s</b>.</small>" % e(r["recebedor"]) if r.get("recebedor") else ""
    corpo = """<style>
.pix{{margin-top:28px;background:var(--cerrado);color:#fff;border-radius:18px;padding:22px}}
.pix span{{display:block;color:var(--on-dark-muted)}}
.pix code{{display:block;font-family:var(--body);font-weight:600;font-size:1.2rem;margin:6px 0 16px;overflow-wrap:anywhere;user-select:all}}
.pix button{{min-height:48px;padding:0 20px;border:0;border-radius:12px;background:var(--ipe);color:var(--cerrado);font:600 1rem var(--body);cursor:pointer}}
.pix small{{display:block;margin-top:14px;color:var(--on-dark-muted)}}.pix small b{{color:#fff}}
.passos{{margin:24px 0 0;padding-left:1.3em;max-width:62ch}}.passos li{{margin-bottom:10px}}
</style>
<main><div class="wrap">
  <p class="eyebrow">Roda de Prosa</p>
  <h1>O Prosa pergunta. Você ajuda a continuar perguntando.</h1>
  <div class="texto"><p>Com R$ 10 por mês, você mantém no ar um jornalismo independente, feito em Jataí. E pergunta ao convidado antes de todo mundo.</p></div>
  <div class="acoes"><a class="btn ipe" href="#pix">Quero entrar para a Roda</a></div>
  <h2>Escolha o seu lugar</h2>
  <div class="pacotes">{niveis}</div>
  <h2 id="pix">Como apoiar pelo Pix</h2>
  <div class="pix"><span>Chave Pix</span><code id="chave">{chave}</code><button type="button" id="copiar">Copiar a chave</button>{receb}</div>
  <ol class="passos">
    <li>No aplicativo do seu banco, abra o Pix e cole a chave.</li>
    <li>Digite o valor e escolha <b>agendar</b>, com repetição <b>mensal</b>. O nome muda um pouco de banco para banco.</li>
    <li><a href="{zap}" target="_blank" rel="noopener">Avise o Prosa no WhatsApp</a>, para começar a receber os avisos da Roda.</li>
  </ol>
  <p class="data">Você cancela quando quiser, no próprio banco. Se preferir, também pode apoiar uma vez só.</p>
  <h2>Combinado</h2>
  <ul class="docs">
    <li><b>Quem apoia não escolhe pauta.</b><small>Você pergunta ao convidado, mas a linha editorial e a fiscalização seguem independentes.</small></li>
    <li><b>As contas ficam abertas.</b><small>Todo mês o Prosa mostra quanto entrou e onde foi usado.</small></li>
    <li><b>Seu nome só aparece se você quiser.</b></li>
    <li><b>O Prosa continua gratuito para todos.</b><small>Entrevistas e fiscalização seguem abertas, na Rádio Jataí Goiás, no Instagram e no YouTube.</small></li>
  </ul>
</div></main>
<script>
document.getElementById('copiar').onclick=function(){{
  var b=this,c=document.getElementById('chave');
  function ok(){{b.textContent='Chave copiada';setTimeout(function(){{b.textContent='Copiar a chave'}},2500)}}
  function sel(){{var r=document.createRange();r.selectNodeContents(c);var s=getSelection();s.removeAllRanges();s.addRange(r);b.textContent='Selecionada: copie';}}
  if(navigator.clipboard) navigator.clipboard.writeText(c.textContent).then(ok,sel); else sel();
}};
</script>
""".format(niveis=niveis, chave=e(r["chave_pix"].strip()), receb=receb, zap=e(zap))
    return cabeca("Roda de Prosa: apoie o Prosa Pública", desc, SITE + "/apoie/", SITE + "/media/og-prosa.jpg", 1200, 630) + corpo + RODAPE


def pagina_midiakit(kit, n_entrevistas, audiencia=None):
    desc = "Apoie o Prosa Pública, o programa sobre Jataí na Rádio Jataí Goiás: quem acompanha, o que sua marca ganha e como apoiar."
    itens = list((audiencia or {}).get("itens", []))
    nums = [x for x in itens if x.get("numero") not in (None, "")] or list(kit.get("audiencia", []))
    if n_entrevistas:
        nums.append({"numero": n_entrevistas, "rotulo": "entrevistas completas no YouTube", "lido_em": datetime.now(BRT).date().isoformat()})
    lidos = [x["lido_em"] for x in itens if x.get("lido_em")]
    atual = "números atualizados em " + data_curta(max(lidos)) if lidos else kit.get("atualizado")
    zap = "https://wa.me/5564992841210?text=" + re.sub(r"[^A-Za-z0-9\-_.~]", lambda m: "".join("%%%02X" % b for b in m.group(0).encode()),
                                                         "Olá! Vi o mídia kit e quero saber como apoiar o Prosa Pública.")
    pacotes = "".join("<article><h3>%s</h3><span class=\"valor\">%s</span><ul>%s</ul></article>" % (
        e(p.get("nome")), e(p.get("valor")), "".join("<li>%s</li>" % e(i) for i in p.get("inclui", []))) for p in kit.get("pacotes", []))
    bloco_ouvinte = convite_roda()
    corpo = """<style>
.kit-topo .acoes{{margin-top:24px}}
.ganha{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,240px),1fr));gap:16px;margin-top:28px}}
.ganha article{{border:1px solid var(--line);border-radius:18px;padding:20px;display:flex;flex-direction:column;gap:10px}}
.ganha h3{{font-family:var(--display);font-size:1.3rem;line-height:1.15;margin:0}}
.ganha p{{margin:0;color:var(--muted)}}
.ex{{margin-top:auto;border-radius:12px;background:var(--cerrado);color:#fff;padding:14px;min-height:96px;box-sizing:border-box;display:flex;flex-direction:column;justify-content:center;gap:4px}}
.ex small{{color:var(--on-dark-muted);font-size:.75rem;letter-spacing:.06em;text-transform:uppercase}}
.ex b{{color:var(--ipe);line-height:1.3}}
</style>
<main><div class="wrap">
  <div class="kit-topo">
  <p class="eyebrow">Mídia kit · {atual}</p>
  <h1>Quem é de Jataí já está nesta conversa. Falta a sua marca.</h1>
  <div class="texto"><p>O Prosa Pública vai ao ar de segunda a sexta, das 16h às 18h, na Rádio Jataí Goiás, e continua no Instagram e no YouTube. É gente da cidade falando da cidade, para quem mora, compra e trabalha aqui.</p></div>
  <div class="nums">{principais}</div>
  <div class="acoes"><a class="btn ipe" href="{zap}" target="_blank" rel="noopener">Quero apoiar: chamar no WhatsApp</a></div>
  </div>
  <h2>O que a sua marca ganha</h2>
  <div class="ganha">
    <article><h3>É falada no rádio</h3><p>Seu nome dito por quem apresenta, no meio de uma conversa que o ouvinte quer ouvir.</p><div class="ex"><small>Exemplo no ar</small><b>“O Gente de Jataí tem o apoio da Sua Marca.”</b></div></article>
    <article><h3>Aparece na tela</h3><p>Sua marca na transmissão ao vivo do Instagram, junto da entrevista.</p><div class="ex"><small>Exemplo na tela</small><b>Apoio: Sua Marca</b></div></article>
    <article><h3>Fica a um toque</h3><p>Seu espaço no site, com link direto para o WhatsApp, o Instagram ou a página do seu negócio.</p><div class="ex"><small>Exemplo no site</small><b>Sua Marca · Fale com a gente →</b></div></article>
  </div>
  <h2>Formas de apoiar</h2>
  <div class="pacotes">{pacotes}</div>
  <h2>Quem acompanha</h2>
  <div class="nums">{outros}</div>
  <p class="data">Os números de redes sociais são do perfil @prosapublica. Cada um mostra a data em que foi lido.</p>
  <h2>Como funciona</h2>
  <ul class="docs">{regras}</ul>
  <aside class="apoio" aria-label="Rádio Jataí Goiás">
    <b>No ar pela Rádio Jataí Goiás, a voz do Sudoeste Goiano.</b>
    <p>O Prosa faz parte da programação da rádio. <a href="https://radiojataigoiasavozdosudoestegoiano.com/" target="_blank" rel="noopener">Conheça e ouça a Rádio Jataí Goiás</a>.</p>
  </aside>
  {ouvinte}
  <div class="acoes"><a class="btn ipe" href="{zap}" target="_blank" rel="noopener">Conversar pelo WhatsApp</a><a class="btn ghost" href="/">Ouvir o Prosa ao vivo</a></div>
</div></main>
""".format(atual=e(atual), principais="".join(cartao_audiencia(x) for x in nums[:3]), outros="".join(cartao_audiencia(x) for x in nums[3:]),
           pacotes=pacotes, regras="".join("<li><b>%s</b></li>" % e(r) for r in kit.get("regras", [])), zap=e(zap), ouvinte=bloco_ouvinte)
    return cabeca("Mídia kit | Prosa Pública", desc, SITE + "/midia-kit/", SITE + "/media/og-prosa.jpg", 1200, 630) + corpo + RODAPE


def escreve(caminho, texto):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho, "w", encoding="utf-8") as f:
        f.write(texto)


def data_programa(v):
    """Data em que a entrevista foi ao ar: a primeira data citada na descrição do vídeo
    (como 23/12 ou 16/12/2026), ou, sem ela, a data de publicação no YouTube."""
    pub = quando(v.get("publicado"))
    m = re.search(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{4}))?\b", v.get("descricao") or "")
    if m and pub:
        dia, mes = int(m.group(1)), int(m.group(2))
        ano = int(m.group(3)) if m.group(3) else pub.year
        try:
            d = datetime(ano, mes, dia, tzinfo=BRT)
            if not m.group(3) and d.date() > pub.date():
                d = d.replace(year=ano - 1)
            if d.date() <= pub.date():
                return d.date().isoformat()
        except ValueError:
            pass
    return pub.date().isoformat() if pub else ""


def main():
    y = json.load(open(YT, encoding="utf-8"))
    videos = [v for v in y.get("videos", []) if v.get("id") and not v.get("short")]
    try:
        mapa = json.load(open(MAPA, encoding="utf-8"))
    except Exception:
        mapa = {}
    slugs = dict(mapa.get("slugs", {}))
    resumos = mapa.get("resumos", {})
    usados = set(slugs.values())
    for v in sorted(videos, key=lambda v: v.get("publicado") or ""):
        if v["id"] in slugs:
            continue
        base = s = slug(v["titulo"])
        n = 2
        while s in usados:
            s = "%s-%d" % (base, n)
            n += 1
        slugs[v["id"]] = s
        usados.add(s)

    try:
        _f = json.load(open(FISC, encoding="utf-8"))
    except Exception:
        _f = {}
    pautas_ok = [p for p in visiveis(_f.get("pautas")) if p.get("id") and p.get("titulo")]

    # Refaz a pasta das páginas do zero, para não sobrar página de vídeo removido.
    if os.path.isdir(PASTA):
        shutil.rmtree(PASTA)
    os.makedirs(PASTA)
    for i, v in enumerate(videos):
        outros = (videos[:i] + videos[i + 1:])[:2]
        pauta = pautas_ok[i % len(pautas_ok)] if pautas_ok else None
        os.makedirs(os.path.join(PASTA, slugs[v["id"]]))
        with open(os.path.join(PASTA, slugs[v["id"]], "index.html"), "w", encoding="utf-8") as f:
            f.write(pagina_entrevista(v, slugs, resumos, outros, pauta))
    with open(os.path.join(PASTA, "index.html"), "w", encoding="utf-8") as f:
        f.write(pagina_lista(videos, slugs))

    extras = []
    try:
        fisc = json.load(open(FISC, encoding="utf-8"))
    except Exception:
        fisc = {}
    pautas = [p for p in visiveis(fisc.get("pautas")) if p.get("id") and p.get("titulo")]
    if os.path.isdir("fiscalizacao"):
        shutil.rmtree("fiscalizacao")
    if pautas:
        escreve("fiscalizacao/index.html", pagina_fiscalizacao(pautas))
        extras.append(SITE + "/fiscalizacao/")
        for p in pautas:
            escreve("fiscalizacao/%s/index.html" % p["id"], pagina_pauta(p, pautas))
            extras.append("%s/fiscalizacao/%s/" % (SITE, p["id"]))
    try:
        kit = json.load(open(KIT, encoding="utf-8"))
    except Exception:
        kit = None
    if kit:
        try:
            aud = json.load(open(AUD, encoding="utf-8"))
        except Exception:
            aud = None
        escreve("midia-kit/index.html", pagina_midiakit(kit, len(videos), aud))
        extras.append(SITE + "/midia-kit/")

    if os.path.isdir("apoie"):
        shutil.rmtree("apoie")
    if roda():
        escreve("apoie/index.html", pagina_apoie(roda()))
        extras.append(SITE + "/apoie/")

    hoje = datetime.now(timezone.utc).date().isoformat()
    urls = [(SITE + "/", hoje), (SITE + "/programas/", (videos[0].get("publicado") or hoje)[:10] if videos else hoje)]
    urls += [("%s/%s/%s/" % (SITE, PASTA, slugs[v["id"]]), (v.get("publicado") or hoje)[:10]) for v in videos]
    urls += [(u, (fisc.get("atualizado") or hoje)[:10]) for u in extras]
    with open("sitemap.xml", "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
        for u, d in urls:
            f.write("  <url><loc>%s</loc><lastmod>%s</lastmod></url>\n" % (e(u), d))
        f.write("</urlset>\n")
    with open("robots.txt", "w", encoding="utf-8") as f:
        f.write("User-agent: *\nAllow: /\n\nSitemap: %s/sitemap.xml\n" % SITE)

    manuais = mapa.get("datas_manuais", {})
    datas = {v["id"]: manuais.get(v["id"]) or data_programa(v) for v in videos}
    novo = {"slugs": slugs, "resumos": resumos, "datas": datas, "datas_manuais": manuais,
            "_datas_formato": "datas: dia em que cada entrevista foi ao ar, calculado sozinho. Para corrigir um, ponha em datas_manuais {\"ID_DO_VIDEO\": \"AAAA-MM-DD\"}.",
            "_resumos_formato": "{\"ID_DO_VIDEO\": \"texto\"}: resumo próprio que substitui a descrição do YouTube na página da entrevista"}
    if novo != mapa:
        json.dump(novo, open(MAPA, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("Páginas geradas:", len(videos), "entrevistas,", len(pautas), "pautas de fiscalização")


if __name__ == "__main__":
    main()
