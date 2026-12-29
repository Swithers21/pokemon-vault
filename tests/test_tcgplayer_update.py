"""Checks of update_tcgplayer_data.py: which TCGplayer products are cards and which are sealed, and how a run reads sets
(against a pretend TCGCSV, so nothing here needs the internet).   python tests/test_tcgplayer_update.py
"""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import update_tcgplayer_data as up  # noqa: E402


def product(pid, name, image=1, **fields):
    return {"productId": pid, "name": name, "imageCount": image, "extendedData": [{"name": k, "value": v} for k, v in fields.items()]}


class Classify(unittest.TestCase):
    def sealed_of(self, p):
        return up.compact_products([p])[0][4]

    def test_numbered_card(self):
        self.assertEqual(self.sealed_of(product(1, "Pikachu", Number="025/198", Rarity="Common", **{"Card Type": "Lightning"})), 0)

    def test_cards_without_a_number(self):
        # English movie promo with a type, HP and attacks; the Japanese way of writing the type; a Japanese promo with only a rarity
        self.assertEqual(self.sealed_of(product(2, "Ancient Mew", Rarity="Promo", **{"Card Type": "Psychic", "HP": "30"})), 0)
        self.assertEqual(self.sealed_of(product(3, "Ancient Mew (The Power of One movie pamphlet)", Rarity="None", CardType="Psychic", HP="30")), 0)
        self.assertEqual(self.sealed_of(product(4, "Venusaur", Rarity="Rare")), 0)
        self.assertEqual(self.sealed_of(product(5, "No. 2 Trainer (2013)", Rarity="Promo", **{"Card Type": "Trainer - Item"})), 0)

    def test_sealed_products(self):
        self.assertEqual(self.sealed_of(product(6, "Scarlet & Violet 151 Elite Trainer Box", CardText="x", UPC="820650853142")), 1)
        self.assertEqual(self.sealed_of(product(7, "Code Card - 30th Celebration Elite Trainer Box", Rarity="Code Card")), 1)
        self.assertEqual(self.sealed_of(product(8, "Battle Academy 2024")), 1)
        self.assertEqual(self.sealed_of(product(9, "Booster Box", Rarity="Rare", UPC="1")), 1)   # (a barcode means it's sold in a store)

    def test_row_contents(self):
        row = up.compact_products([product(3, "Ancient Mew (The Power of One movie pamphlet)", Rarity="None", CardType="Psychic", Stage="Basic")])[0]
        self.assertEqual(row[:6], [3, "Ancient Mew (The Power of One movie pamphlet)", "", "None", 0, 0])
        self.assertEqual(row[6:], ["Psychic", "Basic"])   # (the type is read from "CardType" too)
        sealed = up.compact_products([product(8, "Battle Academy 2024", image=0)])[0]
        self.assertEqual(sealed[4:], [1, 1, "", ""])


class Run(unittest.TestCase):
    """A whole run against a pretend TCGCSV, to see a card TCGplayer added without marking its set as changed turn up."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = self.tmp.name
        up.CACHE_DIR = os.path.join(base, "cache")
        up.HISTORY_DIR = os.path.join(up.CACHE_DIR, "history")
        up.STATE_FILE = os.path.join(up.CACHE_DIR, "state.json")
        up.OUT_FILE = os.path.join(base, "tcgplayer-data.js")
        up.VERSION_FILE = os.path.join(base, "tcgplayer-data-version.js")
        up.PAUSE_SECONDS = 0
        self.products = [product(1, "Pikachu", Number="025/198", Rarity="Common", **{"Card Type": "Lightning"})]
        self.calls = []
        self.updated = "2026-12-28T20:05:50+0000"

        def fake(path, retries=3):
            self.calls.append(path)
            if path == "/last-updated.txt":
                return self.updated.encode()
            if path == "/tcgplayer/categories":
                return json.dumps({"results": [{"categoryId": 3, "name": "Pokemon"}, {"categoryId": 85, "name": "Pokemon Japan"}]}).encode()
            if path == "/tcgplayer/3/groups":
                return json.dumps({"results": [{"groupId": 10, "name": "Test Set", "abbreviation": "TS", "publishedOn": "2020-01-01T00:00:00", "modifiedOn": "x"}]}).encode()
            if path == "/tcgplayer/85/groups":
                return json.dumps({"results": []}).encode()
            if path == "/tcgplayer/3/10/products":
                return json.dumps({"results": self.products}).encode()
            if path == "/tcgplayer/3/10/prices":
                return json.dumps({"results": [{"productId": p["productId"], "subTypeName": "Normal", "marketPrice": 1.0, "lowPrice": 0.5} for p in self.products
                                               if p["productId"] != 99]}).encode()
            raise AssertionError(path)
        self.real = up.fetch
        up.fetch = fake
        sys.argv = ["update_tcgplayer_data.py", "--scheduled"]

    def tearDown(self):
        up.fetch = self.real
        self.tmp.cleanup()

    def run_it(self):
        up.SCHEDULED = False
        out = os.devnull
        with open(out, "w") as sink:
            real, up.sys.stdout = up.sys.stdout, sink
            try:
                code = up.main()
            finally:
                up.sys.stdout = real
        self.assertEqual(code, 0)
        with open(up.OUT_FILE, encoding="ascii") as f:
            text = f.read()
        return json.loads(text[text.index("window.TCG_DATA = ") + 18:].rstrip().rstrip(";"))

    def ids(self, data):
        return sorted(r[0] for r in data["products"])

    def test_new_card_in_an_unchanged_set(self):
        self.assertEqual(self.ids(self.run_it()), [1])
        self.products.append(product(2, "Ancient Mew", Rarity="Promo", **{"Card Type": "Psychic", "HP": "30"}))   # (set still says modifiedOn "x")
        self.updated = "2026-12-29T20:05:50+0000"
        before = self.calls.count("/tcgplayer/3/10/products")
        data = self.run_it()
        self.assertEqual(self.ids(data), [1, 2])
        self.assertEqual(self.calls.count("/tcgplayer/3/10/products"), before + 1)
        mew = [r for r in data["products"] if r[0] == 2][0]
        self.assertEqual(mew[6:7], [0])   # (not flagged sealed)

    def test_a_price_for_an_unlisted_product_is_read_once_not_every_day(self):
        self.run_it()
        orig = self.products[:]
        # prices name product 99, which is never in the product list
        real = up.fetch

        def with_orphan(path, retries=3):
            body = real(path, retries)
            if path == "/tcgplayer/3/10/prices":
                rows = json.loads(body)["results"]
                rows.append({"productId": 99, "subTypeName": "Normal", "marketPrice": 3.0, "lowPrice": 2.0})
                return json.dumps({"results": rows}).encode()
            return body
        up.fetch = with_orphan
        self.updated = "2026-12-29T20:05:50+0000"
        before = self.calls.count("/tcgplayer/3/10/products")
        self.run_it()
        self.assertEqual(self.calls.count("/tcgplayer/3/10/products"), before + 1)
        self.updated = "2026-12-30T20:05:50+0000"
        self.run_it()
        self.assertEqual(self.calls.count("/tcgplayer/3/10/products"), before + 1)   # (noted as missing: not read again)
        self.assertEqual(self.products, orig)

    def test_rebuilds_when_the_build_changed(self):
        self.run_it()
        calls = len(self.calls)
        up.SCHEDULED = False
        with open(os.devnull, "w") as sink:
            real, up.sys.stdout = up.sys.stdout, sink
            try:
                self.assertEqual(up.main(), 0)   # same TCGCSV day: nothing to do
                self.assertEqual(len(self.calls), calls + 1)
                with open(up.STATE_FILE) as f:
                    state = json.load(f)
                state["build"] = up.BUILD_VERSION - 1
                with open(up.STATE_FILE, "w") as f:
                    json.dump(state, f)
                self.assertEqual(up.main(), 0)
            finally:
                up.sys.stdout = real
        self.assertGreater(len(self.calls), calls + 3)   # (an older build is rebuilt even on the same day)


if __name__ == "__main__":
    unittest.main(verbosity=1)
