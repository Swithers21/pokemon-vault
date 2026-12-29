"""One-off: rarity values of products that have a Rarity but no number and no other card data."""
import gzip, json, time, urllib.request, collections

UA = "PokemonVault-audit/1.0 (personal Pokemon card tracker; one-off check)"


def get(url, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(req, timeout=90) as r:
                b = r.read()
                if (r.headers.get("Content-Encoding") or "").lower() == "gzip":
                    b = gzip.decompress(b)
                return json.loads(b)
        except Exception:
            time.sleep(2 + 3 * i)
    return None


def ext(p):
    return {(i.get("name") or ""): (i.get("value") or "").strip() for i in (p.get("extendedData") or [])}


CARDKEYS = ("Card Type", "CardType", "HP", "Stage", "Attack 1", "Attack 2", "Weakness", "Retreat Cost", "RetreatCost", "Resistance")
for cat in (3, 85):
    gs = (get("https://tcgcsv.com/tcgplayer/%d/groups" % cat) or {}).get("results") or []
    by_rarity, samples, upc_cards = collections.Counter(), collections.defaultdict(list), 0
    both = 0
    for g in gs:
        d = get("https://tcgcsv.com/tcgplayer/%d/%s/products" % (cat, g["groupId"]))
        time.sleep(0.12)
        for p in (d or {}).get("results") or []:
            e = ext(p)
            if e.get("Number"):
                continue
            has_card = any(k in e for k in CARDKEYS)
            if has_card and "UPC" in e:
                upc_cards += 1
            if not has_card and e.get("Rarity"):
                r = e["Rarity"]
                by_rarity[r] += 1
                if len(samples[r]) < 6:
                    samples[r].append((g["name"], p["name"], "UPC" in e))
    print("\n##### category %d: card-data products that also carry a UPC: %d" % (cat, upc_cards))
    for r, n in by_rarity.most_common(30):
        print("  rarity %r: %d  e.g. %s" % (r, n, samples[r]))
