import json, re, urllib.request
raw = urllib.request.urlopen("https://swithers21.github.io/pokemon-vault/tcgplayer-data.js", timeout=60).read().decode("utf-8")
data = json.loads(raw[raw.index("{"):raw.rindex("}") + 1])
rows = {r[0]: r for r in data["products"]}
for pid in (108589, 482427, 617407, 617408, 674624):
    r = rows.get(pid)
    if not r:
        print(pid, "MISSING"); continue
    print(pid, r[2], "| group:", data["groups"][r[1]][1], "| number:", repr(r[3]), "| rarity:", data["rarities"][r[4]] if r[4] >= 0 else "-", "| sealed flag:", r[6])
print("cards:", sum(1 for r in data["products"] if r[6] != 1), "sealed:", sum(1 for r in data["products"] if r[6] == 1), "generated:", data.get("generated"))
