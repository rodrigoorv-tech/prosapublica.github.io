"""Atualiza dados/youtube.json com as entrevistas do canal do Prosa.

O canal vem de dados/config.json, campo "youtube_canal": pode ser o @ (ex.: @ProsaPublica),
a URL do canal ou o ID que começa com UC.

Como monta a lista (sem chave de API):
1. Lê a aba "Vídeos" do canal (com as páginas seguintes), que traz todos os vídeos
   enviados. Transmissões ao vivo ficam na aba "Ao vivo" e Shorts na aba "Shorts".
2. Junta com o feed RSS do canal (que só traz os 15 mais recentes) e com a lista
   já salva, para nada sumir se o YouTube mudar a página.
3. Abre uma vez a página de cada vídeo novo para conferir a data, se é do canal e
   se não é transmissão ao vivo. Ao vivo e Shorts ficam de fora.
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


def walk(o, ids, tokens):
    if isinstance(o, dict):
        vr = o.get("videoRenderer") or o.get("gridVideoRenderer")
        if isinstance(vr, dict) and vr.get("videoId"):
            ids.append(vr["videoId"])
        lv = o.get("lockupViewModel")
        if isinstance(lv, dict) and lv.get("contentId") and "VIDEO" in str(lv.get("contentType", "VIDEO")):
            ids.append(lv["contentId"])
        cc = o.get("continuationCommand")
        if isinstance(cc, dict) and cc.get("token"):
            tokens.append(cc["token"])
        for v in o.values():
            walk(v, ids, tokens)
    elif isinstance(o, list):
        for v in o:
            walk(v, ids, tokens)


def ids_aba_videos(cid):
    """IDs da aba Vídeos do canal, do mais novo para o mais antigo."""
    html = get("https://www.youtube.com/channel/%s/videos" % cid)
    data = json_after(html, "var ytInitialData =") or json_after(html, "ytInitialData =")
    if not data:
        return []
    m = re.search(r'"INNERTUBE_CLIENT_VERSION":"([^"]+)"', html)
    versao = m.group(1) if m else "2.20241201.00.00"
    ids, tokens = [], []
    walk(data, ids, tokens)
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
        walk(r, ids, tokens)
    out = []
    for i in ids:
        if i not in out:
            out.append(i)
    return out


def rss(cid):
    xml = get("https://www.youtube.com/feeds/videos.xml?channel_id=" + cid)
    ns = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}
    out = {}
    for e in ET.fromstring(xml).findall("a:entry", ns):
        vid = e.findtext("yt:videoId", namespaces=ns)
        link = e.find("a:link", ns).get("href")
        out[vid] = {"titulo": e.findtext("a:title", namespaces=ns), "publicado": e.findtext("a:published", namespaces=ns), "short": "/shorts/" in link}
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
        aba = ids_aba_videos(cid)
    except Exception as e:
        print("Não consegui ler a aba Vídeos:", e)
        aba = []
    print("Aba Vídeos:", len(aba), "vídeos")
    try:
        feed = rss(cid)
    except Exception as e:
        print("Não consegui ler o RSS:", e)
        feed = {}

    candidatos = []
    for vid in aba + list(feed) + list(salvos):
        if vid not in candidatos:
            candidatos.append(vid)

    videos = []
    for vid in candidatos[:MAX_VIDEOS]:
        if vid in excluidos:
            continue
        f = feed.get(vid, {})
        if f.get("short"):
            continue
        s = salvos.get(vid)
        if s and s.get("conferido"):
            v = dict(s)
            if f.get("titulo"):
                v["titulo"] = f["titulo"]
            videos.append(v)
            continue
        try:
            d = detalhes(vid)
        except Exception as e:
            print("Falha ao abrir", vid, e)
            d = None
        if d is None:
            if s:
                videos.append(s)  # não deu para conferir agora: fica como estava
            continue
        if d["canal"] and d["canal"] != cid:
            continue
        if d["ao_vivo"]:
            print("Fora da lista (transmissão ao vivo):", vid, d["titulo"])
            excluidos.add(vid)
            continue
        videos.append({
            "id": vid,
            "titulo": f.get("titulo") or d["titulo"] or (s or {}).get("titulo") or "",
            "publicado": f.get("publicado") or d["publicado"] or (s or {}).get("publicado") or "",
            "link": "https://www.youtube.com/watch?v=" + vid,
            "short": False,
            "conferido": True,
        })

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
