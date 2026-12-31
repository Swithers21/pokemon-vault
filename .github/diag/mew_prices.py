import json, urllib.request
def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "pokemon-vault-diag"})
    return json.loads(urllib.request.urlopen(req, timeout=60).read().decode("utf-8"))
IDS = (108589, 482427, 617407, 617408, 674624)
raw = urllib.request.urlopen("https://swithers21.github.io/pokemon-vault/tcgplayer-data.js", timeout=60).read().decode("utf-8")
data = json.loads(raw[raw.index("{"):raw.rindex("}") + 1])
print("generated:", data.get("generated"), "format:", data.get("format"), "subtypes:", data.get("subtypes"))
rows = {r[0]: r for r in data["products"]}
print("--- what the app has")
for pid in IDS:
    r = rows[pid]
    print(pid, r[2], "| price list:", r[5], "| sealed:", r[6], "| noPhoto:", r[7])
print("--- what TCGplayer (via TCGCSV) says right now")
for cat, grp in ((3, 2374), (85, 24172)):
    try:
        res = get("https://tcgcsv.com/tcgplayer/%d/%d/prices" % (cat, grp)).get("results") or []
    except Exception as e:
        print("group", grp, "prices failed:", e); continue
    print("group", grp, "has", len(res), "price rows")
    for row in res:
        if row.get("productId") in IDS:
            print("  ", row)
    have = {row.get("productId") for row in res}
    for pid in IDS:
        if pid in rows and rows[pid][1] is not None and data["groups"][rows[pid][1]][0] == grp and pid not in have:
            print("   no price row at all for", pid)
# how common is this: unnumbered cards with no price at all vs numbered
unn = [r for r in data["products"] if r[6] != 1 and not r[3]]
print("unnumbered cards:", len(unn), "of which no price:", sum(1 for r in unn if not r[5]))
num = [r for r in data["products"] if r[6] != 1 and r[3]]
print("numbered cards:", len(num), "of which no price:", sum(1 for r in num if not r[5]))
