"""One-off: which TCGplayer products without a card number are really cards? Prints key counts and samples."""
import gzip, json, re, time, urllib.request, collections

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
SEALED = re.compile(r"\b(box|pack|packs|deck|tin|bundle|case|binder|sleeves?|display|collection|blister|booster|set|kit|playmat|mat|figure|album|folder|coin|poster|badge|pin|stand|code|tote|bag|case|carton|starter|trove|chest|portfolio|toploader|dice|counter|marker|deck box|storage)\b", re.I)
for cat in (3, 85):
    gs = (get("https://tcgcsv.com/tcgplayer/%d/groups" % cat) or {}).get("results") or []
    num_keys, un_keys = collections.Counter(), collections.Counter()
    n_num = n_un = n_card = n_rarity_only = n_none = 0
    samples_none, samples_rar, samples_card = [], [], []
    ct_values = collections.Counter()
    for g in gs:
        d = get("https://tcgcsv.com/tcgplayer/%d/%s/products" % (cat, g["groupId"]))
        time.sleep(0.12)
        for p in (d or {}).get("results") or []:
            e = ext(p)
            if e.get("Number"):
                n_num += 1
                for k in e:
                    num_keys[k] += 1
                ct_values[e.get("Card Type") or e.get("CardType") or "-"] += 1
            else:
                n_un += 1
                for k in e:
                    un_keys[k] += 1
                if any(k in e for k in CARDKEYS):
                    n_card += 1
                    if len(samples_card) < 25 and not (len(samples_card) % 1):
                        samples_card.append((g["name"], p["name"], e.get("Card Type") or e.get("CardType"), e.get("HP")))
                elif "Rarity" in e:
                    n_rarity_only += 1
                    if len(samples_rar) < 40:
                        samples_rar.append((g["name"], p["name"], e.get("Rarity")))
                else:
                    n_none += 1
                    if not SEALED.search(p["name"]) and len(samples_none) < 70:
                        samples_none.append((g["name"], p["name"]))
    print("\n##### category %d: numbered %d | unnumbered %d: card keys %d, rarity only %d, nothing %d" % (cat, n_num, n_un, n_card, n_rarity_only, n_none))
    print("keys on numbered:", dict(num_keys.most_common(25)))
    print("keys on unnumbered:", dict(un_keys.most_common(25)))
    print("card type values on numbered (top 25):", dict(ct_values.most_common(25)))
    print("rarity-only samples:", samples_rar)
    print("nothing-but-name samples that don't look sealed:")
    for s in samples_none:
        print("   ", s)
