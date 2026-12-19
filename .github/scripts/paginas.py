"""Gera as páginas que o Google e o WhatsApp conseguem ler.

A página inicial monta as listas com JavaScript, e o robô de busca vê pouco dela.
Este script cria páginas prontas em HTML a partir de dados/youtube.json:

- programas/<nome-da-entrevista>/index.html, uma para cada entrevista do YouTube,
  com o vídeo, a data, o texto da descrição e a imagem de prévia para o WhatsApp;
- programas/index.html, com todas as entrevistas;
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
GA = "G-BEKKZ7PJBT"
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
.apoio{margin-top:56px;background:var(--surface);border-radius:20px;padding:24px}
.apoio p{margin:8px 0 0;color:var(--muted)}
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
  <nav aria-label="Principal"><a href="/">Ouvir ao vivo</a><a href="/programas/">Entrevistas</a><a href="/#pauta">Mande sua pauta</a><a href="/#anuncie">Anuncie</a></nav>
</div></header>
""".format(ga=GA, t=e(titulo), d=e(descricao), u=e(url), img=e(imagem), w=img_w, h=img_h, tipo=tipo, css=ESTILO, extra=extra)


RODAPE = """<footer><div class="wrap">
  <span>Prosa Pública · Jataí, Goiás · Seg a sex, 16h às 18h, na Rádio Jataí Goiás</span>
  <span><a href="https://wa.me/5564992841210" target="_blank" rel="noopener">WhatsApp (64) 99284-1210</a> · <a href="https://www.instagram.com/prosapublica/" target="_blank" rel="noopener">@prosapublica</a> · <a href="https://www.youtube.com/@ProsaPublica" target="_blank" rel="noopener">YouTube</a></span>
</div></footer>
</body>
</html>
"""


def cartao(v, slugs):
    return '<li><a href="/{p}/{s}/"><img loading="lazy" alt="" src="https://i.ytimg.com/vi/{id}/mqdefault.jpg" width="320" height="180"><b>{t}</b><small>{d}</small></a></li>'.format(
        p=PASTA, s=slugs[v["id"]], id=e(v["id"]), t=e(limpa(v["titulo"])), d=e(data_br(v.get("publicado"))))


def pagina_entrevista(v, slugs, resumos, outros):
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
    <p>Mande sua pauta para o Prosa pelo <a href="https://wa.me/5564992841210" target="_blank" rel="noopener">WhatsApp</a>. Comércios e instituições de Jataí também podem <a href="/#anuncie">apoiar o programa</a>.</p>
  </aside>
  {mais}
</article></main>
""".format(t=e(titulo), iso=e(v.get("publicado", "")), d=e(data_br(v.get("publicado"))), id=e(v["id"]),
           texto=paragrafos(texto) or "<p>Entrevista completa do Prosa Pública, o programa sobre Jataí que vai ao ar de segunda a sexta, das 16h às 18h, na Rádio Jataí Goiás.</p>",
           zap=e(compartilhar),
           mais=('<h2>Mais entrevistas</h2>\n<ul class="lista">%s</ul>\n<p class="acoes"><a class="btn ghost" href="/programas/">Todas as entrevistas</a></p>'
                 % "".join(cartao(o, slugs) for o in outros)) if outros else "")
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

    # Refaz a pasta das páginas do zero, para não sobrar página de vídeo removido.
    if os.path.isdir(PASTA):
        shutil.rmtree(PASTA)
    os.makedirs(PASTA)
    for i, v in enumerate(videos):
        outros = (videos[:i] + videos[i + 1:])[:6]
        os.makedirs(os.path.join(PASTA, slugs[v["id"]]))
        with open(os.path.join(PASTA, slugs[v["id"]], "index.html"), "w", encoding="utf-8") as f:
            f.write(pagina_entrevista(v, slugs, resumos, outros))
    with open(os.path.join(PASTA, "index.html"), "w", encoding="utf-8") as f:
        f.write(pagina_lista(videos, slugs))

    hoje = datetime.now(timezone.utc).date().isoformat()
    urls = [(SITE + "/", hoje), (SITE + "/programas/", (videos[0].get("publicado") or hoje)[:10] if videos else hoje)]
    urls += [("%s/%s/%s/" % (SITE, PASTA, slugs[v["id"]]), (v.get("publicado") or hoje)[:10]) for v in videos]
    with open("sitemap.xml", "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
        for u, d in urls:
            f.write("  <url><loc>%s</loc><lastmod>%s</lastmod></url>\n" % (e(u), d))
        f.write("</urlset>\n")
    with open("robots.txt", "w", encoding="utf-8") as f:
        f.write("User-agent: *\nAllow: /\n\nSitemap: %s/sitemap.xml\n" % SITE)

    novo = {"slugs": slugs, "resumos": resumos,
            "_resumos_formato": "{\"ID_DO_VIDEO\": \"texto\"}: resumo próprio que substitui a descrição do YouTube na página da entrevista"}
    if novo != mapa:
        json.dump(novo, open(MAPA, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("Páginas geradas:", len(videos))


if __name__ == "__main__":
    main()
