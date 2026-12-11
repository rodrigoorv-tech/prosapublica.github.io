"""Atualiza dados/youtube.json com os vídeos mais recentes do canal do Prosa.

Usa o feed RSS público do YouTube (sem chave de API). O canal vem de
dados/config.json, campo "youtube_canal": pode ser o @ (ex.: @prosapublicajatai),
a URL do canal ou o ID que começa com UC.
"""
import json, re, sys, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime, timezone

CFG = "dados/config.json"
OUT = "dados/youtube.json"
UA = {"User-Agent": "Mozilla/5.0 (prosapublica.com.br atualizador)", "Accept-Language": "pt-BR"}

def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")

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

def main():
    cfg = json.load(open(CFG, encoding="utf-8"))
    canal = (cfg.get("youtube_canal") or "").strip()
    if not canal:
        print("youtube_canal vazio em dados/config.json: nada a fazer.")
        return
    cid = channel_id(canal)
    xml = get("https://www.youtube.com/feeds/videos.xml?channel_id=" + cid)
    ns = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015", "media": "http://search.yahoo.com/mrss/"}
    root = ET.fromstring(xml)
    videos = []
    for e in root.findall("a:entry", ns):
        vid = e.findtext("yt:videoId", namespaces=ns)
        link = e.find("a:link", ns).get("href")
        videos.append({
            "id": vid,
            "titulo": e.findtext("a:title", namespaces=ns),
            "publicado": e.findtext("a:published", namespaces=ns),
            "link": link,
            "short": "/shorts/" in link,
        })
    novo = {"canal_id": cid, "canal": canal, "videos": videos[:12]}
    try:
        antigo = json.load(open(OUT, encoding="utf-8"))
        antigo.pop("atualizado", None)
    except Exception:
        antigo = None
    if antigo == novo:
        print("Sem vídeos novos.")
        return
    novo["atualizado"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    json.dump(novo, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("youtube.json atualizado:", len(videos), "vídeos")

if __name__ == "__main__":
    main()
