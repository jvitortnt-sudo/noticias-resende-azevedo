"""Atualiza news.json com as manchetes mais recentes de fontes oficiais.

Guarda só título, link, data e fonte (nada do texto das matérias).
Uma fonte que falhar é ignorada; se todas falharem, o news.json anterior é mantido.
Uso: python scripts/update_news.py [caminho/news.json]
"""
import html, json, re, sys, urllib.request
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

FONTES = [
    ("STJ", "https://res.stj.jus.br/hrestp-c-portalp/RSS.xml"),
    ("STF", "https://noticias.stf.jus.br/feed/"),
    ("TJMG", "https://www.tjmg.jus.br/data/rss/noticiasTJMG.xml"),
    ("CNJ", "https://www.cnj.jus.br/feed/"),
    ("ANAC", "https://www.gov.br/anac/pt-br/noticias/RSS"),
]
POR_FONTE = 6
TOTAL = 18
UA = "Mozilla/5.0 (compatible; ResendeAzevedoNews/1.0; +https://www.resendeazevedo.com.br)"


def baixar(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/rss+xml, application/xml, text/xml"})
    with urllib.request.urlopen(req, timeout=25) as r:
        raw = r.read()
    for enc in ("utf-8", "iso-8859-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


def tag(bloco, nome):
    m = re.search(rf"<{nome}[^>]*>(.*?)</{nome}>", bloco, re.S | re.I)
    if not m:
        return ""
    v = m.group(1).strip()
    v = re.sub(r"^<!\[CDATA\[(.*)\]\]>$", r"\1", v, flags=re.S).strip()
    v = re.sub(r"<[^>]+>", "", v)
    return html.unescape(html.unescape(v)).strip()


def data_iso(txt):
    if not txt:
        return None
    try:
        d = parsedate_to_datetime(txt)
    except (TypeError, ValueError):
        try:
            d = datetime.fromisoformat(txt.replace("Z", "+00:00"))
        except ValueError:
            # formato do STJ: "Seg, dez 21 2026 06:50:00" (horário de Brasília)
            m = re.search(r"([a-zç]{3})\w*\s+(\d{1,2})\s+(\d{4})\s+(\d{1,2}):(\d{2})", txt.lower())
            meses = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
            if not m or m.group(1) not in meses:
                return None
            d = datetime(int(m.group(3)), meses.index(m.group(1)) + 1, int(m.group(2)),
                         int(m.group(4)), int(m.group(5)), tzinfo=timezone(timedelta(hours=-3)))
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d.astimezone(timezone.utc).isoformat()


def ler(fonte, url):
    xml = baixar(url)
    if "<item" not in xml:
        raise ValueError("resposta sem itens de RSS")
    itens = []
    for bloco in re.findall(r"<item\b.*?</item>", xml, re.S | re.I)[:POR_FONTE]:
        titulo, link = tag(bloco, "title"), tag(bloco, "link")
        if not titulo or not link.startswith(("http://", "https://")):
            continue
        link = link.replace("http://www.tjmg.jus.br", "https://www.tjmg.jus.br")
        itens.append({"fonte": fonte, "titulo": titulo[:180], "link": link,
                      "data": data_iso(tag(bloco, "pubDate") or tag(bloco, "dc:date"))})
    return itens


def main():
    destino = sys.argv[1] if len(sys.argv) > 1 else "news.json"
    todos, ok = [], []
    for fonte, url in FONTES:
        try:
            itens = ler(fonte, url)
            todos += itens
            ok.append(fonte)
            print(f"{fonte}: {len(itens)} itens")
        except Exception as e:  # uma fonte fora do ar não derruba as outras
            print(f"{fonte}: ignorada ({e})")
    if not todos:
        print("nenhuma fonte respondeu; news.json mantido")
        return
    todos.sort(key=lambda i: i["data"] or "", reverse=True)
    saida = {"atualizado": datetime.now(timezone.utc).isoformat(), "fontes": ok, "itens": todos[:TOTAL]}
    with open(destino, "w", encoding="utf-8") as f:
        json.dump(saida, f, ensure_ascii=False, indent=1)
    print(f"gravado {destino} com {len(saida['itens'])} itens")


if __name__ == "__main__":
    main()
