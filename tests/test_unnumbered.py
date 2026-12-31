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


def pc_card(pc_id, name, console, loose, vol=40):
    """What PriceCharting's search lists for a card (prices are in cents)."""
    return {"id": pc_id, "product-name": name, "console-name": console, "loose-price": loose, "sales-volume": vol}


@test("a card TCGplayer has never priced gets PriceCharting's ungraded price, with your key", phone=True)
def pricecharting_fills_gap(browser, kind):
    with browser.page(kind) as page:
        mankey = product_id(page, "Mankey")
        pika = product_id(page, "Pikachu", "025/165")
    seed = {"collection": [record(id="rMan", productId=mankey, name="Mankey", setName="Miscellaneous Cards & Products", number="007", rarity="Promo"),
                           record(id="rPika", productId=pika, name="Pikachu", setName="SV: Scarlet & Violet 151", number="025/165")]}
    # no key: nothing is looked up, it counts as $0 and says how to fix that
    with browser.page(kind, seed=seed) as page:
        page.evaluate("CardVault.openDetails('rMan')")
        page.wait_for_selector("#pcFallbackBox")
        body = page.inner_text("#pcFallbackBox")
        check("PriceCharting key" in body and "own estimate" in body, "no key: %r" % body)
        check(page.evaluate("CardVault.gapLookups().map(r => r.id)") == ["rMan"], "only the unpriced card needs a lookup")
        check(not any("pricecharting" in c for c in page.pc_calls), "nothing should be asked without a key")
        no_problems(page)
    # with a key: the price is looked up in the background and used
    with browser.page(kind, seed=dict(seed, settings={"pcToken": "TESTKEY"})) as page:
        page.pc_search.append(pc_card(777, "Mankey #7", "Pokemon Miscellaneous Cards & Products", 1850))
        page.evaluate("CardVault.openDetails('rMan')")
        page.wait_for_selector("#pcFallbackBox")
        page.wait_for_function("document.querySelector('#pcFallbackBox').innerText.includes('18.50')", timeout=15000)
        body = page.inner_text("#pcFallbackBox")
        check("PriceCharting" in body and "TCGplayer doesn't have a price" in body, "the box: %r" % body)
        value = page.evaluate("CardVault.state().collection.map(r => r.id)")
        total = page.evaluate("(() => { const c = CardVault.state().collection; return c.map(r => CardVault.unitValue ? CardVault.unitValue(r) : null); })()")
        check(any(abs(v - 18.5) < 0.005 for v in total if v), "the total uses it: %s" % total)
        check(value == ["rMan", "rPika"], "collection: %s" % value)
        # TCGplayer's own price is never replaced
        pika = page.evaluate("CardVault.priceInfo(CardVault.state().collection.find(r => r.id === 'rPika'))")
        check(pika["from"] == "tcgplayer" and pika["unit"] > 0, "a TCGplayer-priced card keeps its price: %s" % pika)
        # your own estimate wins
        page.fill("#eValue", "30")
        page.click("#editForm button[type=submit]")
        check(abs(page.evaluate("CardVault.unitValue(CardVault.state().collection.find(r => r.id === 'rMan'))") - 30) < 0.005, "your estimate wins")
        no_problems(page)
    # a key it doesn't accept: say so, still $0
    with browser.page(kind, seed=dict(seed, settings={"pcToken": "WRONG"})) as page:
        page.evaluate("CardVault.openDetails('rMan')")
        page.wait_for_selector("#pcFallbackBox")
        page.wait_for_function("document.querySelector('#pcFallbackBox').innerText.includes('accept')", timeout=15000)
        no_problems(page)


@test("those prices are looked up in the background, and PriceCharting having none is said plainly", phone=True)
def pricecharting_background(browser, kind):
    with browser.page(kind) as page:
        mankey = product_id(page, "Mankey")
    seed = {"collection": [record(id="rMan", productId=mankey, name="Mankey", setName="Miscellaneous Cards & Products", number="007", rarity="Promo")],
            "settings": {"pcToken": "TESTKEY"}}
    with browser.page(kind, seed=seed) as page:
        page.pc_search.append(pc_card(778, "Mankey #7", "Pokemon Miscellaneous Cards & Products", 925))
        page.wait_for_function("CardVault.priceInfo(CardVault.state().collection[0]).unit === 9.25", timeout=15000)
        info = page.evaluate("CardVault.priceInfo(CardVault.state().collection[0])")
        check(info["from"] == "pricecharting", "valued from PriceCharting: %s" % info)
        no_problems(page)
    with browser.page(kind, seed=seed) as page:   # (PriceCharting lists nothing for it)
        page.evaluate("CardVault.openDetails('rMan')")
        page.wait_for_function("document.querySelector('#pcFallbackBox').innerText.includes('either')", timeout=15000)
        check(page.evaluate("CardVault.priceInfo(CardVault.state().collection[0]).unit") is None, "still no price")
        no_problems(page)
