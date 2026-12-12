from pathlib import Path
import unittest

from ingest import narrative_specs, validate_catalog, validate_inputs


class IngestionValidationTests(unittest.TestCase):
    def test_manifest_rejects_missing_and_unexpected_names(self):
        manifest = Path(__file__).with_name('expected-datasheets.txt')
        expected = [Path(name) for name in manifest.read_text().splitlines() if name]
        validate_inputs(expected, manifest)
        with self.assertRaisesRegex(ValueError, 'Missing: .*Unexpected: replacement.pdf'):
            validate_inputs([*expected[1:], Path('replacement.pdf')], manifest)
        with self.assertRaisesRegex(ValueError, 'Duplicate PDF filenames'):
            validate_inputs([*expected, Path('other') / expected[0]], manifest)

    def test_conditional_power_and_referenced_part_number(self):
        description = ('Module (P/N TEST-100); a separate SKU from another product '
                       '(P/N TEST-200); up to 80 W without dGPU.')
        fields = {field: (value, evidence) for field, value, evidence in narrative_specs('Test', description)}
        self.assertEqual(fields['Product Part Number'][0], 'TEST-100')
        self.assertEqual(fields['Maximum System Power without dGPU [W]'], (80, 'up to 80 W without dGPU'))

    def test_source_page_must_exist(self):
        with self.assertRaisesRegex(ValueError, 'Invalid source location'):
            validate_catalog(
                [{'Product': 'Example'}],
                [['Example', 'Product', 'Example', 'example.pdf', 2, 'Identity', 'Example']],
                [['Example', 'example.pdf', 1, 1, 1, 'Parsed']],
            )
