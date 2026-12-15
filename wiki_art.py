"""Cover art from Wikipedia for games Steam can't illustrate.

Console exclusives (God of War Laufey, Mario Kart World, Marvel's Wolverine...)
have no Steam page, so the build has no art for them. English Wikipedia's
game articles carry the cover in their infobox, and the MediaWiki API is
public and keyless:

  1. resolve the article: exact title first (batched, 50 per request),
     then a full-text search for the rest
  2. accept it only if it has an `{{Infobox video game}}` whose release years
     fit the game (so "Star Fox (2026)" never gets the 1993 cover)
  3. read the infobox `image =` file and ask the API for a <=460px thumbnail

Results go to wiki_art.json: name -> {page, file, img, w, h} or {"none": date}.
Misses are retried after RECHECK_DAYS, because upcoming games get articles
and covers late. Cover images on Wikipedia are mostly non-free (fair use);
the page credits Wikipedia and links to the article.

  python wiki_art.py               # fetch everything still missing art
  python wiki_art.py --limit 100   # only the 100 highest-ranked
"""
import json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import date, timedelta
from difflib import SequenceMatcher

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "wiki_art.json")
API = "https://en.wikipedia.org/w/api.php"
UA = {"User-Agent": "GameCalBuild/1.0 (static game release calendar generator; python-urllib)"}
RECHECK_DAYS = 14
PAUSE = 3.0          # seconds between requests. Anonymous clients get HTTP 429
                     # after ~7 quick requests; 3s keeps under that without the
                     # 30-60s back-off waits a faster pace triggers.


class RateLimited(Exception):
    pass


def api(params):
    params = dict(params, format="json", formatversion="2", maxlag="5")
    url = API + "?" + urllib.parse.urlencode(params)
    for attempt in range(4):
        time.sleep(PAUSE)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
                data = json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code in (429, 503):
                wait = 30 * (attempt + 1)
                print(f"    rate limited (HTTP {e.code}), waiting {wait}s")
                time.sleep(wait)
                continue
            raise
        if data.get("error", {}).get("code") == "maxlag":
            time.sleep(10)
            continue
        return data
    raise RateLimited()


def load():
    return json.load(open(CACHE, encoding="utf-8")) if os.path.exists(CACHE) else {}


def save(cache):
    json.dump(cache, open(CACHE, "w", encoding="utf-8"), indent=1, ensure_ascii=False, sort_keys=True)


def _fold(s):
    s = s.lower()
    for a, b in (("é", "e"), ("ō", "o"), ("ū", "u"), ("’", "'"), ("–", "-"), ("—", "-")):
        s = s.replace(a, b)
    s = re.sub(r"[®™©]", "", s)
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def _base(name):
    """'Star Fox (2026)' -> ('Star Fox', 2026)"""
    m = re.match(r"^(.*?)\s*\((\d{4})\)\s*$", name)
    return (m.group(1), int(m.group(2))) if m else (name, None)


def _title_ok(name, title):
    a = _fold(_base(name)[0])
    b = _fold(re.sub(r"\s*\([^)]*\)\s*$", "", title))
    if a == b:
        return True
    nums = lambda s: re.findall(r"\b\d+\b|\b[ivx]{2,4}\b", s)
    if nums(a) != nums(b):          # sequels must match: Slay the Spire 2 != Slay the Spire
        return False
    if SequenceMatcher(None, a, b).ratio() >= 0.88:
        return True
    wa, wb = a.split(), b.split()
    # "Pokémon Waves" -> "Pokémon Winds and Waves": every word present, same lead word
    return len(wa) >= 2 and wa[0] == wb[0] and all(w in wb for w in wa)


def _infobox(text):
    m = re.search(r"\{\{\s*infobox video game\s*(\||\n)", text or "", re.I)
    if not m:
        return None
    # take the template body up to its matching close
    depth, i = 0, m.start()
    while i < len(text):
        if text.startswith("{{", i):
            depth += 1; i += 2; continue
        if text.startswith("}}", i):
            depth -= 1; i += 2
            if depth == 0:
                return text[m.start():i]
            continue
        i += 1
    return text[m.start():]


def _image_file(box):
    m = re.search(r"^\s*\|\s*(?:image|cover)\s*=\s*(.+)$", box, re.M | re.I)
    if not m:
        return None
    v = m.group(1).strip()
    v = re.sub(r"^\[\[\s*(?:file|image)\s*:", "", v, flags=re.I)
    v = re.sub(r"^(?:file|image)\s*:", "", v, flags=re.I)
    v = v.split("|")[0].split("]]")[0].strip()
    return v if re.search(r"\.(jpe?g|png|webp|gif|svg)$", v, re.I) else None


def _years_ok(box, year):
    m = re.search(r"^\s*\|\s*released?\s*=(.*?)(?=^\s*\|\s*\w+\s*=|\Z)", box, re.M | re.S | re.I)
    ys = [int(y) for y in re.findall(r"\b(19[7-9]\d|20[0-4]\d)\b", m.group(1))] if m else []
    # An older article (the 1998 Ocarina, the 2024 Dragon's Dogma 2) is a
    # different product. Ports that list the new platform's date still pass.
    return not ys or max(ys) >= year - 1


def _check(pages, names_for, year_of, out):
    """pages: API page objects with section-0 wikitext. Fill out[name] = (title, file)."""
    for p in pages:
        if p.get("missing") or "revisions" not in p:
            continue
        box = _infobox(p["revisions"][0]["slots"]["main"]["content"])
        if not box:
            continue
        f = _image_file(box)
        for n in names_for.get(p["title"], []):
            if n in out or not _title_ok(n, p["title"]):
                continue
            if f and _years_ok(box, year_of[n]):
                out[n] = (p["title"], f)


def _section0(titles):
    d = api({"action": "query", "redirects": "1", "prop": "revisions", "rvprop": "content",
             "rvslots": "main", "rvsection": "0", "titles": "|".join(titles)})
    q = d.get("query", {})
    hop = {}
    for k in ("normalized", "redirects"):
        for r in q.get(k, []):
            hop[r["from"]] = r["to"]
    return q.get("pages", []), hop


def fetch(games, limit=None):
    """games: dicts with name, year, score. Only those lacking art are passed in."""
    cache = load()
    today = date.today()
    fresh = lambda c: c.get("none") and date.fromisoformat(c["none"]) > today - timedelta(days=RECHECK_DAYS)
    todo, seen = [], set()
    for g in sorted(games, key=lambda g: -g.get("score", 0)):
        n = g["name"]
        if n in seen:
            continue
        seen.add(n)
        c = cache.get(n)
        if c and (c.get("img") or fresh(c)):
            continue
        todo.append(g)
    if limit:
        todo = todo[:limit]
    if not todo:
        print("  Wikipedia art: nothing to check")
        return cache
    year_of = {g["name"]: g["year"] for g in todo}
    print(f"  Wikipedia art: checking {len(todo)} titles...")
    found = {}

    try:
        # 1. exact titles, 50 per request
        for i in range(0, len(todo), 50):
            chunk = todo[i:i + 50]
            ask = {}
            for g in chunk:
                base, yr = _base(g["name"])
                for t in ([f"{base} ({yr} video game)"] if yr else []) + [base, f"{base} (video game)"]:
                    ask.setdefault(t, []).append(g["name"])
            titles = list(ask)
            for j in range(0, len(titles), 50):
                pages, hop = _section0(titles[j:j + 50])
                names_for = {}
                for t, ns in ask.items():
                    tt = t
                    while tt in hop:
                        tt = hop[tt]
                    names_for.setdefault(tt, []).extend(ns)
                _check(pages, names_for, year_of, found)
        print(f"    exact titles: {len(found)} found")

        # 2. full-text search for the rest
        rest = [g for g in todo if g["name"] not in found]
        cand = {}
        for k, g in enumerate(rest, 1):
            base, _ = _base(g["name"])
            d = api({"action": "query", "list": "search", "srsearch": f"{base} video game",
                     "srlimit": "5", "srprop": ""})
            for r in d.get("query", {}).get("search", []):
                if _title_ok(g["name"], r["title"]):
                    cand.setdefault(r["title"], []).append(g["name"])
            if k % 50 == 0:
                print(f"    searched {k}/{len(rest)}")
        titles = list(cand)
        before = len(found)
        for j in range(0, len(titles), 50):
            pages, hop = _section0(titles[j:j + 50])
            names_for = {}
            for t, ns in cand.items():
                tt = t
                while tt in hop:
                    tt = hop[tt]
                names_for.setdefault(tt, []).extend(ns)
            _check(pages, names_for, year_of, found)
        print(f"    search: {len(found) - before} more found")

        # 3. file -> thumbnail URL
        files = sorted({f for _, f in found.values()})
        info = {}
        for j in range(0, len(files), 50):
            d = api({"action": "query", "prop": "imageinfo", "iiprop": "url|size",
                     "iiurlwidth": "460", "titles": "|".join("File:" + f for f in files[j:j + 50])})
            q = d.get("query", {})
            back = {r["to"]: r["from"] for r in q.get("normalized", [])}
            for p in q.get("pages", []):
                ii = (p.get("imageinfo") or [None])[0]
                if not ii:
                    continue
                key = back.get(p["title"], p["title"])[5:]
                url = (ii.get("thumburl") or ii.get("url") or "").split("?")[0]
                if url:
                    info[_fold(key)] = {"img": url, "w": ii.get("thumbwidth") or ii.get("width"),
                                        "h": ii.get("thumbheight") or ii.get("height")}
        for g in todo:
            n = g["name"]
            hit = found.get(n)
            meta = hit and info.get(_fold(hit[1]))
            cache[n] = dict(meta, page=hit[0], file=hit[1]) if meta else {"none": today.isoformat()}
    except RateLimited:
        print("    Wikipedia kept rate-limiting; nothing new saved, run again later")
    save(cache)
    got = sum(1 for g in todo if cache.get(g["name"], {}).get("img"))
    print(f"  Wikipedia art: {got}/{len(todo)} covers")
    return cache


def covers():
    return {n: c for n, c in load().items() if c.get("img")}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    import schedule, hype
    limit = None
    if "--limit" in sys.argv:
        limit = int(sys.argv[sys.argv.index("--limit") + 1])
    games = schedule.load()
    steam = json.load(open(os.path.join(HERE, "steam_cache.json"), encoding="utf-8"))
    need = []
    for g in games:
        if steam.get(g["name"]):
            continue
        g["score"] = hype.heuristic(g)
        need.append(g)
    fetch(need, limit)
