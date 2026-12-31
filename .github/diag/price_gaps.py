import json, urllib.request, collections
def get(url, headers=None, timeout=40):
    req = urllib.request.Request(url, headers=dict({"User-Agent": "pokemon-vault-diag"}, **(headers or {})))
    return urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8")
raw = get("https://swithers21.github.io/pokemon-vault/tcgplayer-data.js", timeout=90)
data = json.loads(raw[raw.index("{"):raw.rindex("}") + 1])
groups = data["groups"]
P = lambda r: r + [0] * (10 - len(r))
rows = [P(r) for r in data["products"]]
def priced(r):
    pr = r[5] or []
    return any(isinstance(pr[j + 1], (int, float)) or isinstance(pr[j + 2], (int, float)) for j in range(0, len(pr) - 2, 6))
tot = collections.Counter()
by_group = collections.Counter()
samples = collections.defaultdict(list)
for r in rows:
    g = groups[r[1]]
    jp = len(g) > 4 and g[4] == 1
    kind = "sealed" if r[6] == 1 else "card"
    lang = "jp" if jp else "en"
    ok = priced(r)
    tot[(kind, lang, ok)] += 1
    if not ok and kind == "card":
        by_group[(lang, g[1])] += 1
        if len(samples[(lang, g[1])]) < 2: samples[(lang, g[1])].append("%s %s" % (r[2], r[3]))
print("generated", data.get("generated"))
for k in sorted(tot): print(k, tot[k])
print("--- sets with the most unpriced CARDS")
for (lang, name), n in by_group.most_common(25):
    print(n, lang, name, "|", "; ".join(samples[(lang, name)]))
print("unpriced cards in", len(by_group), "sets")
# can anything else price them?
for label, url, hdr in (
    ("pokemontcg.io", "https://api.pokemontcg.io/v2/cards?q=name:%22Ancient%20Mew%22&pageSize=3&select=id,name,set,tcgplayer,cardmarket", {}),
    ("tcgdex", "https://api.tcgdex.net/v2/en/cards?name=Ancient%20Mew", {}),
    ("pricecharting api (no key)", "https://www.pricecharting.com/api/products?t=x&q=ancient+mew", {}),
):
    try:
        body = get(url, hdr)
        print("OK", label, body[:600].replace("\n", " "))
    except Exception as e:
        print("FAIL", label, e)
