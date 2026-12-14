import json
import unittest
from pathlib import Path
from app import Catalog

ROOT = Path(__file__).resolve().parent


def logical_value(value):
    kind = "number" if type(value) in (int, float) else type(value).__name__
    return kind, value


class TestStaticDeployment(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.public = ROOT / "public"
        cls.catalog = json.loads((cls.public / "catalog.json").read_text(encoding="utf-8"))
        cls.config = json.loads((ROOT / "vercel.json").read_text(encoding="utf-8"))
        cls.script = (cls.public / "app.js").read_text(encoding="utf-8")

    def test_static_site_assets_exist(self):
        for name in ("index.html", "app.js", "style.css", "catalog.json"):
            self.assertTrue((self.public / name).is_file(), name)

    def test_static_output_configuration_is_preserved(self):
        self.assertIsNone(self.config["framework"])
        self.assertEqual(self.config["outputDirectory"], "public")

    def test_static_catalog_has_expected_records(self):
        self.assertEqual(
            self.catalog["stats"],
            {"products": 20, "sources": 548, "rows": 466, "fields": 89},
        )
        self.assertNotIn("ai_available", self.catalog)

    def test_every_static_catalog_value_has_evidence(self):
        catalog_values = {
            (product["Product"], field): value
            for product in self.catalog["products"]
            for field, value in product.items()
            if value is not None and value != ""
        }
        source_values = {
            (source["Product"], source["Field"]): source["Value"]
            for source in self.catalog["sources"]
        }
        self.assertEqual(catalog_values, source_values)

    def test_static_catalog_matches_the_workbook(self):
        self.assert_catalog_parity(Catalog(ROOT / "catalog.xlsx").data(), self.catalog)

    def assert_catalog_parity(self, workbook, browser):
        self.assertEqual(browser["fields"], workbook["fields"])
        self.assertEqual(browser["stats"], workbook["stats"])

        def products(dataset):
            records = {}
            fields = set(dataset["fields"])
            for row in dataset["products"]:
                product = row["Product"]
                self.assertNotIn(product, records, f"Duplicate product: {product}")
                self.assertFalse(row.keys() - fields, f"Unexpected product fields: {product}")
                records[product] = {
                    field: logical_value(value) for field, value in row.items() if value is not None and value != ""
                }
            return records

        def sources(dataset):
            records = {}
            for row in dataset["sources"]:
                key = row["Product"], row["Field"]
                self.assertNotIn(key, records, f"Duplicate source: {key}")
                records[key] = {field: logical_value(value) for field, value in row.items() if field != "id"}
            return records

        self.assertEqual(products(browser), products(workbook), "Product identities or specification values differ")
        self.assertEqual(sources(browser), sources(workbook), "Catalog source evidence differs")

    def test_static_frontend_uses_authoritative_api(self):
        self.assertIn("fetch('/catalog.json')", self.script)
        self.assertIn("fetch('/api/ask'", self.script)
        self.assertNotIn("answerQuestion", self.script)



if __name__ == "__main__":
    unittest.main()
