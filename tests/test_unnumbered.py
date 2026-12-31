"""Cards TCGplayer lists with no printed card number (movie and magazine promos, old Japanese promos): they are cards, so
they turn up in searches, goals and sets, and their lines say what they are (no "None" rarity, no empty number)."""
from harness import test, check, no_problems
from test_core import record, product_id

PAMPHLET = "Ancient Mew (The Power of One movie pamphlet)"


@test("cards with no card number are found by name, with a line that says so", phone=True, smoke=True)
def unnumbered_search(browser, kind):
    with browser.page(kind) as page:
        names = page.evaluate("CardVault.searchByName('ancient mew', 50).items.map(p => p.name + '|' + p.number + '|' + p.rarity)")
        check(sorted(names) == ["Ancient Mew (Nintedo Error Print)||", "Ancient Mew (The Power of One movie pamphlet)||", "Ancient Mew|1|Promo"],
              "name search: %s" % names)   # ("None" is no rarity at all)
        page.evaluate("CardVault.openAdd()")
        page.click("#goName")
        page.fill("#nameQuery", "power of one")
        page.wait_for_selector("#nameOut .result")
        text = page.inner_text("#nameOut")
        check("Power of One movie pamphlet" in text and "No card number" in text, "result: %r" % text)
        check("None" not in text and ", ," not in text, "no stray words in the line: %r" % text)
        page.click("#nameOut .result")
        page.wait_for_selector("#pickedForm")
        check("No card number" in page.inner_text("#drawerBody"), "the picked card says it has no number: %r" % page.inner_text("#drawerBody")[:300])
        check("None" not in page.inner_text("#drawerBody").replace("None selected", ""), "no 'None' rarity shown")
        page.click("#pickedForm button[type=submit]")
        recs = page.evaluate("CardVault.state().collection.map(r => ({n: r.name, num: r.number, set: r.setName, lang: r.language, rar: r.rarity}))")
        check(len(recs) == 1 and recs[0]["num"] == "" and recs[0]["set"] == "Unnumbered Promotional cards" and recs[0]["lang"] == "Japanese" and recs[0]["rar"] == "",
              "added: %s" % recs)
        no_problems(page)


@test("cards with no number are in Card search, sets, goals and the details page", phone=True)
def unnumbered_everywhere(browser, kind):
    pid = None
    with browser.page(kind) as page:
        pid = product_id(page, PAMPHLET)
    seed = {"collection": [record(productId=pid, name="Ancient Mew", productName=PAMPHLET, setName="Unnumbered Promotional cards", number="", language="Japanese")]}
    with browser.page(kind, seed=seed) as page:
        # Card search: each print is listed under its own name
        page.evaluate("CardVault.setTab('search')")
        page.wait_for_selector("#csQ")
        page.fill("#csQ", "ancient mew")
        page.wait_for_selector("#csOut .cs-card")
        head = page.inner_text("#csOut .results-head")
        check("3 cards" in head and "3 printings" in head, "Card search: %r" % head)
        check("You have 1" in page.inner_text("#csOut"), "it knows you have one: %r" % page.inner_text("#csOut")[:300])
        # the set counts every card in it, numbered or not
        sets = page.evaluate("CardVault.setsData().map(s => ({name: s.group.name, total: s.total, have: s.have}))")
        check(sets == [{"name": "Unnumbered Promotional cards", "total": 3, "have": 1}], "sets: %s" % sets)
        # a Pokemon goal counts them, but not an Energy
        prints = page.evaluate("CardVault.monPrints('Mew', '').map(p => p.name)")
        check(PAMPHLET in prints and not any("Energy" in x for x in prints), "Mew goal: %s" % prints)
        energy = page.evaluate("CardVault.monPrints('Fire', '').map(p => p.name)")
        check("Fire Energy" not in energy, "an Energy is never a Pokemon: %s" % energy)
        # the details page
        rid = page.evaluate("CardVault.state().collection[0].id")
        page.evaluate("id => CardVault.openDetails(id)", rid)
        page.wait_for_selector("#drawerBody")
        body = page.inner_text("#drawerBody")
        check("No card number" in body and "None" not in body, "details: %r" % body[max(0, body.find("None") - 80):body.find("None") + 80])
        check("None" not in page.evaluate("CardVault.state().catalog.rarities"), "'None' is not a rarity choice")
        # and a want
        wants = page.evaluate("CardVault.monPrints('Mew', '').length")
        check(wants == 4, "four Mew prints: %s" % wants)
        no_problems(page)


@test("sealed products still stay out of the card lists", phone=True)
def sealed_still_sealed(browser, kind):
    with browser.page(kind) as page:
        r = page.evaluate("""() => { const c = CardVault.state().catalog; const sealed = c.products.filter(p => p.sealed).map(p => p.name);
          return {sealed, found: CardVault.searchByName('elite trainer', 20).items.length}; }""")
        check(any("Elite Trainer Box" in x for x in r["sealed"]) and r["found"] == 0, "sealed products: %s" % r)
        no_problems(page)


@test("a card TCGplayer has no price for can be given your own value", phone=True)
def no_price_own_value(browser, kind):
    with browser.page(kind) as page:
        bare = product_id(page, "Pikachu V Showcase Card")        # (TCGplayer has never priced it)
        priced = product_id(page, "Ancient Mew")                   # (priced)
    seed = {"collection": [record(id="rBare", productId=bare, name="Pikachu V Showcase Card", setName="Test", number=""),
                           record(id="rPriced", productId=priced, name="Ancient Mew", setName="Test", number="1")]}
    with browser.page(kind, seed=seed) as page:
        total = lambda: page.evaluate("CardVault.state().collection.reduce((s, r) => s + (r.manualPrice || 0), 0)")
        page.evaluate("CardVault.openDetails('rPriced')")
        page.wait_for_selector("#editForm")
        check(page.query_selector("#eValue") is None, "a card TCGplayer prices should not ask for your own value")
        page.evaluate("CardVault.openDetails('rBare')")
        page.wait_for_selector("#eValue")
        body = page.inner_text("#drawerBody")
        check("doesn't have a price" in body and "own estimate" in body, "no explanation of the missing price: %r" % body[:400])
        page.fill("#eValue", "12.5")
        page.click("#editForm button[type=submit]")
        check(total() == 12.5, "the estimate was not saved: %s" % total())
        value = page.evaluate("CardVault.state().collection.find(r => r.id === 'rBare').manualPrice")
        check(value == 12.5, "saved value: %s" % value)
        page.evaluate("CardVault.openDetails('rBare')")
        page.wait_for_selector("#editForm")
        check("12.50" in page.inner_text("#drawerBody") and "your estimate" in page.inner_text("#drawerBody"), "the details page should show the estimate")
        no_problems(page)
