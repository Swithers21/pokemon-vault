"""One-off: compare what the live Pokemon Vault website holds with what TCGplayer (TCGCSV) lists right now."""
import gzip, json, re, time, urllib.request

UA = "PokemonVault-audit/1.0 (personal Pokemon card tracker; one-off check)"


def raw(url, tries=3, timeout=120):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                b = r.read()
                if (r.headers.get("Content-Encoding") or "").lower() == "gzip":
                    b = gzip.decompress(b)
                return b
        except Exception as e:
            last = e
            time.sleep(2 + 3 * i)
    print("  (could not read %s: %s)" % (url, last))
    return None


def ext(p):
    return {(i.get("name") or ""): (i.get("value") or "").strip() for i in (p.get("extendedData") or [])}


b = raw("https://swithers21.github.io/pokemon-vault/tcgplayer-data.js")
text = b.decode("utf-8")
live = json.loads(text[text.index("window.TCG_DATA = ") + len("window.TCG_DATA = "):].rstrip().rstrip(";"))
print("live data: generated %s, built %s, %d groups, %d products" % (live["generated"], live["builtAt"], len(live["groups"]), len(live["products"])))
gname = {g[0]: g for g in live["groups"]}
live_ids = {}
for row in live["products"]:
    live_ids[row[0]] = row
    # row: id, group index, name, number, rarity index, prices, sealed...
print("sealed-flagged products in the live data: %d" % sum(1 for r in live["products"] if len(r) > 6 and r[6] == 1))
print("\n=== Ancient Mew in the live data ===")
for r in live["products"]:
    if "ancient mew" in (r[2] or "").lower():
        print("  ", r[0], r[2], "| number", repr(r[3]), "| group", live["groups"][r[1]][1], "| sealed flag", r[6] if len(r) > 6 else 0)
print("group 2374 in live data:", 2374 in gname, gname.get(2374))
print("groups in live data, count with 'Miscellaneous' or 'POP' or 'Blister' in name:", [g[1] for g in live["groups"] if re.search(r"Miscellaneous|POP Series|Blister Excl|First Partner Pack", g[1])])

missing_by_group, mis_total, cardlike_sealed, tc = {}, 0, {}, 0
for cat in (3, 85):
    gs = json.loads(raw("https://tcgcsv.com/tcgplayer/%d/groups" % cat))["results"]
    for g in gs:
        d = raw("https://tcgcsv.com/tcgplayer/%d/%s/products" % (cat, g["groupId"]))
        time.sleep(0.12)
        prods = (json.loads(d).get("results") if d else None) or []
        miss = [p for p in prods if int(p["productId"]) not in live_ids]
        if miss:
            missing_by_group[(cat, g["groupId"], g["name"])] = [(p["productId"], p["name"], ext(p).get("Number", "")) for p in miss]
            mis_total += len(miss)
        for p in prods:
            e = ext(p)
            tc += 1
            if not e.get("Number") and any(k in e for k in ("Rarity", "Card Type", "CardType", "HP", "Stage", "Attack 1")):
                key = (cat, g["name"])
                cardlike_sealed[key] = cardlike_sealed.get(key, 0) + 1
print("\nTCGplayer products now: %d. In TCGplayer but not in the live data: %d" % (tc, mis_total))
for k, v in sorted(missing_by_group.items(), key=lambda kv: -len(kv[1]))[:60]:
    print("  cat %d | group %s %r | %d missing | e.g. %s" % (k[0], k[1], k[2], len(v), v[:4]))
print("\ncard-like products with no number (treated as sealed): cat 3: %d, cat 85: %d" % (
    sum(v for k, v in cardlike_sealed.items() if k[0] == 3), sum(v for k, v in cardlike_sealed.items() if k[0] == 85)))
for k, v in sorted(cardlike_sealed.items(), key=lambda kv: -kv[1])[:45]:
    print("  cat %d | %s | %d" % (k[0], k[1], v))
