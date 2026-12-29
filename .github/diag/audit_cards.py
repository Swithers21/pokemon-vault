"""One-off: what does TCGplayer (through TCGCSV) list for Pokemon, what does the app's updater make of it, and what do two other
public card databases say the sets hold? Prints a report; changes nothing."""
import gzip, json, re, sys, time, urllib.request, urllib.error

UA = "PokemonVault-audit/1.0 (personal Pokemon card tracker; one-off check)"


def get(url, tries=3, timeout=60):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                b = r.read()
                if (r.headers.get("Content-Encoding") or "").lower() == "gzip":
                    b = gzip.decompress(b)
                return json.loads(b.decode("utf-8"))
        except Exception as e:
            last = e
            time.sleep(2 + 3 * i)
    print("  (could not read %s: %s)" % (url, last))
    return None


def norm(s):
    return re.sub(r"[^a-z0-9]+", "", (s or "").lower().replace("\u00e9", "e"))


def ext(p):
    return {(i.get("name") or ""): (i.get("value") or "").strip() for i in (p.get("extendedData") or [])}


print("=== categories with Pokemon in the name ===")
cats = (get("https://tcgcsv.com/tcgplayer/categories") or {}).get("results") or []
print("%d categories in all" % len(cats))
for c in cats:
    if "pok" in (c.get("name") or "").lower() or "pok" in (c.get("displayName") or "").lower():
        print("  %s  %s  (%s)" % (c["categoryId"], c["name"], c.get("modifiedOn")))

allp = {}   # category -> list of (group, product)
groups_by_cat = {}
for cat in (3, 85):
    gs = (get("https://tcgcsv.com/tcgplayer/%d/groups" % cat) or {}).get("results") or []
    groups_by_cat[cat] = gs
    print("\n=== category %d: %d groups ===" % (cat, len(gs)))
    rows = []
    for n, g in enumerate(gs):
        d = get("https://tcgcsv.com/tcgplayer/%d/%s/products" % (cat, g["groupId"]))
        time.sleep(0.12)
        prods = (d or {}).get("results") or []
        allp.setdefault(cat, []).append((g, prods))
        numbered = sum(1 for p in prods if ext(p).get("Number"))
        cardlike_nonumber = sum(1 for p in prods if not ext(p).get("Number") and any(k in ext(p) for k in ("Rarity", "Card Type", "HP", "Stage", "Attack 1")))
        rows.append((g.get("publishedOn") or "", g["groupId"], g.get("name"), g.get("abbreviation"), len(prods), numbered, cardlike_nonumber))
    for r in sorted(rows, reverse=True):
        print("  %s | %s | %s | %s | products %d | numbered %d | card-like but no number %d" % (r[0][:10], r[1], r[2], r[3] or "-", r[4], r[5], r[6]))

print("\n=== anything called Ancient Mew (or Mew with ancient/movie words) in either category ===")
for cat, lst in allp.items():
    for g, prods in lst:
        for p in prods:
            if re.search(r"ancient\s*mew|mew.*(ancient|movie)|(ancient|movie).*mew", p.get("name") or "", re.I):
                print("  cat %d | group %s %r (%s) | %s | %s | %s" % (cat, g["groupId"], g.get("name"), g.get("publishedOn", "")[:10], p["productId"], p.get("name"), json.dumps(ext(p))))

print("\n=== products with no card number that look like single cards (the app calls these sealed products) ===")
total_nn = 0
for cat, lst in allp.items():
    for g, prods in lst:
        nn = [p for p in prods if not ext(p).get("Number") and any(k in ext(p) for k in ("Rarity", "Card Type", "HP", "Stage", "Attack 1"))]
        total_nn += len(nn)
        for p in nn[:6]:
            print("  cat %d | %s | %s | %s | %s" % (cat, g.get("name"), p["productId"], p.get("name"), json.dumps(ext(p))[:200]))
        if len(nn) > 6:
            print("  ... %d more in %s" % (len(nn) - 6, g.get("name")))
print("total card-like products with no number: %d" % total_nn)

print("\n=== products with no number whose name looks like a promo/single card, by words ===")
pat = re.compile(r"\b(promo|movie|prize|jumbo|holo|stamped|trainer|pikachu|mew|charizard)\b", re.I)
seen = 0
for cat, lst in allp.items():
    for g, prods in lst:
        if not re.search(r"misc|promo|other|special|exclusive|prize|gift", g.get("name") or "", re.I):
            continue
        for p in prods:
            if not ext(p).get("Number") and pat.search(p.get("name") or "") and seen < 60:
                seen += 1
                print("  cat %d | %s | %s | %s | %s" % (cat, g.get("name"), p["productId"], p.get("name"), json.dumps(ext(p))[:160]))

# --- other databases
tcg = {}
for cat, lst in allp.items():
    for g, prods in lst:
        tcg.setdefault(cat, []).append((g, sum(1 for p in prods if ext(p).get("Number"))))

def strip_prefix(name):
    return norm(re.sub(r"^[A-Za-z0-9]{1,6}[0-9]*\s*[:\-]\s*", "", name or ""))

for label, url, cat in (("pokemontcg.io English", "https://api.pokemontcg.io/v2/sets?pageSize=250&orderBy=-releaseDate", 3),
                        ("TCGdex English", "https://api.tcgdex.net/v2/en/sets", 3),
                        ("TCGdex Japanese", "https://api.tcgdex.net/v2/ja/sets", 85)):
    print("\n=== %s sets vs TCGplayer category %d ===" % (label, cat))
    d = get(url, timeout=90)
    if not d:
        continue
    sets = d.get("data") if isinstance(d, dict) else d
    print("%d sets" % len(sets or []))
    mine = {}
    for g, n in tcg.get(cat, []):
        mine.setdefault(norm(g.get("name")), (g, n))
        mine.setdefault(strip_prefix(g.get("name")), (g, n))
    unmatched, gaps = [], []
    for s in sets or []:
        if "pokemontcg" in label:
            name, total, rel = s.get("name"), s.get("total"), s.get("releaseDate")
        else:
            name, total, rel = s.get("name"), (s.get("cardCount") or {}).get("total"), s.get("id")
        hit = mine.get(norm(name)) or mine.get(strip_prefix(name))
        if not hit:
            unmatched.append((rel, name, total))
        elif total and total > hit[1]:
            gaps.append((total - hit[1], name, total, hit[1], hit[0].get("name")))
    print("sets with no TCGplayer group of that name: %d" % len(unmatched))
    for r in sorted(unmatched, key=lambda x: str(x[0]), reverse=True)[:70]:
        print("   ", r)
    print("matched sets where the other database lists more cards than TCGplayer has numbered: %d" % len(gaps))
    for r in sorted(gaps, reverse=True)[:70]:
        print("   missing~%d | %s | other %s | TCGplayer %s | (%s)" % r)

print("\n=== pokemontcg.io: Ancient Mew ===")
d = get('https://api.pokemontcg.io/v2/cards?q=name:"Ancient Mew"&select=id,name,number,set,rarity,images', timeout=90)
for c in (d or {}).get("data") or []:
    print("  ", c.get("id"), c.get("name"), c.get("number"), (c.get("set") or {}).get("name"), (c.get("set") or {}).get("releaseDate"), c.get("rarity"))
d = get("https://api.tcgdex.net/v2/en/cards?name=Ancient%20Mew", timeout=90)
print("  tcgdex en:", json.dumps(d)[:400])
