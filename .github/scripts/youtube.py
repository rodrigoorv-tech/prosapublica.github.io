"""Atualiza dados/youtube.json com as entrevistas do canal do Prosa.

O canal vem de dados/config.json, campo "youtube_canal": pode ser o @ (ex.: @ProsaPublica),
a URL do canal ou o ID que começa com UC.

Como monta a lista (sem chave de API):
1. Lê a aba "Vídeos" do canal (com as páginas seguintes), que traz todos os vídeos
   enviados. Transmissões ao vivo ficam na aba "Ao vivo" e Shorts na aba "Shorts".
2. Junta com o feed RSS do canal (que só traz os 15 mais recentes) e com a lista
   já salva, para nada sumir se o YouTube mudar a página.
3. A aba Vídeos decide o que entra; a data vem do RSS ou da lista salva (para vídeos
   antigos, da indicação "há X semanas" da própria aba). Se a aba não puder ser lida,
   usa RSS + lista salva e confere cada vídeo novo na página dele.
"""
import json, re, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime, timezone

CFG = "dados/config.json"
OUT = "dados/youtube.json"
UA = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept-Language": "pt-BR,pt;q=0.9",
    "Cookie": "CONSENT=YES+1; SOCS=CAI",
}
MAX_VIDEOS = 300


def get(url, data=None, extra=None):
    h = dict(UA)
    if extra:
        h.update(extra)
    req = urllib.request.Request(url, data=data, headers=h)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def json_after(html, marker):
    i = html.find(marker)
    if i < 0:
        return None
    i = html.find("{", i)
    try:
        return json.JSONDecoder().raw_decode(html, i)[0]
    except Exception:
        return None


def channel_id(canal):
    canal = canal.strip()
    m = re.search(r"(UC[\w-]{22})", canal)
    if m:
        return m.group(1)
    handle = canal.split("youtube.com/")[-1].strip("/")
    if not handle.startswith("@"):
        handle = "@" + handle
    html = get("https://www.youtube.com/" + handle)
    for pat in (r'"externalId":"(UC[\w-]{22})"', r'<link rel="canonical" href="https://www\.youtube\.com/channel/(UC[\w-]{22})"', r'"channelId":"(UC[\w-]{22})"'):
        m = re.search(pat, html)
        if m:
            return m.group(1)
    raise SystemExit("Não achei o ID do canal para " + canal)


def texto(o):
    if isinstance(o, dict):
        if "simpleText" in o:
            return o["simpleText"]
        if "runs" in o:
            return "".join(r.get("text", "") for r in o["runs"])
        if "content" in o and isinstance(o["content"], str):
            return o["content"]
    return ""


def todos_textos(o, out):
    if isinstance(o, dict):
        for k, v in o.items():
            if k in ("content", "simpleText", "text") and isinstance(v, str):
                out.append(v)
            else:
                todos_textos(v, out)
    elif isinstance(o, list):
        for v in o:
            todos_textos(v, out)
    return out


RELATIVO = re.compile(r"(\d+)\s*(segundo|minuto|hora|dia|semana|m[eê]s|meses|ano|second|minute|hour|day|week|month|year)", re.I)


def walk(o, ids, tokens, info=None):
    if info is None:
        info = {}
    if isinstance(o, dict):
        vr = o.get("videoRenderer") or o.get("gridVideoRenderer")
        if isinstance(vr, dict) and vr.get("videoId"):
            ids.append(vr["videoId"])
            info.setdefault(vr["videoId"], {"titulo": texto(vr.get("title")), "ha": texto(vr.get("publishedTimeText"))})
        lv = o.get("lockupViewModel")
        if isinstance(lv, dict) and lv.get("contentId") and "VIDEO" in str(lv.get("contentType", "VIDEO")):
            ids.append(lv["contentId"])
            md = (lv.get("metadata") or {}).get("lockupMetadataViewModel") or {}
            ha = next((t for t in todos_textos(md.get("metadata"), []) if RELATIVO.search(t)), "")
            info.setdefault(lv["contentId"], {"titulo": texto(md.get("title")), "ha": ha})
        cc = o.get("continuationCommand")
        if isinstance(cc, dict) and cc.get("token"):
            tokens.append(cc["token"])
        for v in o.values():
            walk(v, ids, tokens, info)
    elif isinstance(o, list):
        for v in o:
            walk(v, ids, tokens, info)
    return info


def data_aproximada(ha):
    """Converte "há 3 semanas" / "3 weeks ago" numa data aproximada."""
    from datetime import timedelta
    m = RELATIVO.search(ha or "")
    if not m:
        return ""
    n, u = int(m.group(1)), m.group(2).lower()
    dias = {"seg": 0, "sec": 0, "min": 0, "hor": 0, "hou": 0, "dia": 1, "day": 1, "sem": 7, "wee": 7, "mês": 30, "mes": 30, "mon": 30, "ano": 365, "yea": 365}[u[:3]]
    d = datetime.now(timezone.utc) - timedelta(days=n * dias)
    return d.replace(hour=12, minute=0, second=0, microsecond=0).isoformat()


def ids_aba_videos(cid):
    """IDs da aba Vídeos do canal, do mais novo para o mais antigo."""
    html = get("https://www.youtube.com/channel/%s/videos" % cid)
    data = json_after(html, "var ytInitialData =") or json_after(html, "ytInitialData =")
    if not data:
        return [], {}
    m = re.search(r'"INNERTUBE_CLIENT_VERSION":"([^"]+)"', html)
    versao = m.group(1) if m else "2.20241201.00.00"
    ids, tokens = [], []
    info = walk(data, ids, tokens)
    usados = set()
    for _ in range(20):
        tokens = [t for t in tokens if t not in usados]
        if not tokens or len(ids) >= MAX_VIDEOS:
            break
        tok = tokens[-1]
        usados.add(tok)
        corpo = json.dumps({"context": {"client": {"clientName": "WEB", "clientVersion": versao, "hl": "pt", "gl": "BR"}}, "continuation": tok}).encode()
        try:
            r = json.loads(get("https://www.youtube.com/youtubei/v1/browse?prettyPrint=false", corpo, {"Content-Type": "application/json"}))
        except Exception as e:
            print("Falha ao ler mais vídeos:", e)
            break
        tokens = []
        walk(r, ids, tokens, info)
    out = []
    for i in ids:
        if i not in out:
            out.append(i)
    return out, info


def rss(cid):
    xml = get("https://www.youtube.com/feeds/videos.xml?channel_id=" + cid)
    ns = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015", "media": "http://search.yahoo.com/mrss/"}
    out = {}
    for e in ET.fromstring(xml).findall("a:entry", ns):
        vid = e.findtext("yt:videoId", namespaces=ns)
        link = e.find("a:link", ns).get("href")
        out[vid] = {"titulo": e.findtext("a:title", namespaces=ns), "publicado": e.findtext("a:published", namespaces=ns), "short": "/shorts/" in link,
                    "descricao": (e.findtext("media:group/media:description", namespaces=ns) or "").strip()}
    return out


def detalhes(vid):
    """Dados da página do vídeo: título, data, canal e se é transmissão ao vivo."""
    html = get("https://www.youtube.com/watch?v=" + vid)
    p = json_after(html, "var ytInitialPlayerResponse =") or json_after(html, "ytInitialPlayerResponse =")
    if not p or not p.get("videoDetails"):
        return None
    vd = p["videoDetails"]
    mf = (p.get("microformat") or {}).get("playerMicroformatRenderer") or {}
    data = mf.get("publishDate") or mf.get("uploadDate") or ""
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", data):
        data += "T12:00:00+00:00"
    return {
        "titulo": vd.get("title"),
        "publicado": data,
        "canal": vd.get("channelId") or mf.get("externalChannelId"),
        "ao_vivo": bool(vd.get("isLiveContent") or vd.get("isLive") or vd.get("isUpcoming")),
        "descricao": (vd.get("shortDescription") or "").strip(),
    }


def quando(v):
    try:
        return datetime.fromisoformat(v["publicado"].replace("Z", "+00:00"))
    except Exception:
        return datetime.min.replace(tzinfo=timezone.utc)


def main():
    cfg = json.load(open(CFG, encoding="utf-8"))
    canal = (cfg.get("youtube_canal") or "").strip()
    if not canal:
        print("youtube_canal vazio em dados/config.json: nada a fazer.")
        return
    try:
        antigo = json.load(open(OUT, encoding="utf-8"))
    except Exception:
        antigo = {}
    if antigo.get("canal") == canal and antigo.get("canal_id"):
        cid = antigo["canal_id"]
    else:
        cid = channel_id(canal)
    salvos = {v["id"]: v for v in antigo.get("videos", []) if v.get("id")}
    excluidos = set(antigo.get("excluidos", []))  # transmissões ao vivo já conferidas

    try:
        aba, info = ids_aba_videos(cid)
    except Exception as e:
        print("Não consegui ler a aba Vídeos:", e)
        aba, info = [], {}
    print("Aba Vídeos:", len(aba), "vídeos")
    try:
        feed = rss(cid)
    except Exception as e:
        print("Não consegui ler o RSS:", e)
        feed = {}
    print("RSS:", len(feed), "itens; salvos:", len(salvos))

    videos = []
    if aba:
        # A aba Vídeos só tem os vídeos enviados: ao vivo e Shorts ficam em outras abas.
        for vid in aba[:MAX_VIDEOS]:
            if vid in excluidos:
                continue
            f, s, t = feed.get(vid, {}), salvos.get(vid, {}), info.get(vid, {})
            if f.get("short"):
                continue
            videos.append({
                "id": vid,
                "titulo": f.get("titulo") or t.get("titulo") or s.get("titulo") or "",
                "publicado": f.get("publicado") or s.get("publicado") or data_aproximada(t.get("ha")),
                "link": "https://www.youtube.com/watch?v=" + vid,
                "short": False,
                "descricao": f.get("descricao") or s.get("descricao") or "",
            })
        for vid in feed:
            if vid not in aba and not feed[vid].get("short"):
                print("Fora da lista (não está na aba Vídeos, ex.: transmissão ao vivo):", vid, feed[vid]["titulo"])
    else:
        # Sem a aba: junta RSS e lista salva, conferindo cada vídeo novo na página dele.
        for vid in list(dict.fromkeys(list(feed) + list(salvos)))[:MAX_VIDEOS]:
            if vid in excluidos:
                continue
            f, s = feed.get(vid, {}), salvos.get(vid)
            if f.get("short"):
                continue
            if s:
                v = dict(s)
                if f.get("titulo"):
                    v["titulo"] = f["titulo"]
                if f.get("descricao"):
                    v["descricao"] = f["descricao"]
                videos.append(v)
                continue
            try:
                d = detalhes(vid)
            except Exception as e:
                print("Falha ao abrir", vid, e)
                d = None
            if d is None or (d["canal"] and d["canal"] != cid):
                continue
            if d["ao_vivo"]:
                print("Fora da lista (transmissão ao vivo):", vid, d["titulo"])
                excluidos.add(vid)
                continue
            videos.append({"id": vid, "titulo": f.get("titulo") or d["titulo"] or "", "publicado": f.get("publicado") or d["publicado"] or "",
                           "link": "https://www.youtube.com/watch?v=" + vid, "short": False,
                           "descricao": f.get("descricao") or d.get("descricao") or ""})

    # A descrição vira o texto da página de cada entrevista. O RSS só traz os 15 mais
    # recentes; para os mais antigos, abre a página do vídeo (poucos por vez).
    buscas = 0
    for v in videos:
        if v.get("descricao") or buscas >= 15:
            continue
        buscas += 1
        try:
            d = detalhes(v["id"])
        except Exception as e:
            print("Falha ao ler a descrição de", v["id"], e)
            continue
        if d and d.get("descricao"):
            v["descricao"] = d["descricao"]

    videos.sort(key=quando, reverse=True)
    novo = {"canal_id": cid, "canal": canal, "videos": videos, "excluidos": sorted(excluidos)}
    antigo.pop("atualizado", None)
    if antigo == novo:
        print("Sem vídeos novos.")
        return
    novo["atualizado"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    json.dump(novo, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("youtube.json atualizado:", len(videos), "vídeos")


if __name__ == "__main__":
    main()
