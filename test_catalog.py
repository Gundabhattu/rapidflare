
from openpyxl import load_workbook

wb = load_workbook("catalog.xlsx", data_only=True)

products = list(wb["Products"].values)
sources = list(wb["Sources"].values)
audit = list(wb["Extraction audit"].values)

# Test 1: Product count
assert len(products) - 1 == 20
print("PASS: All 20 products extracted")

# Test 2: Source count
assert len(sources) - 1 == 548
print("PASS: 548 source records available")

# Test 3: Extracted table rows
assert sum(row[3] for row in audit[1:]) == 466
print("PASS: 466 specification rows extracted")

# Test 4: Verify source coverage
catalog_values = {
    (row[0], field): value
    for row in products[1:]
    for field, value in zip(products[0], row)
    if value is not None and value != ""
}

source_values = {
    (row[0], row[1]): row[2]
    for row in sources[1:]
}

assert catalog_values == source_values
print("PASS: Every catalog value has a matching source")

# Test 5: Verify page references
assert all(
    row[3] and isinstance(row[4], int) and row[4] >= 1
    for row in sources[1:]
)
print("PASS: All source page references populated")

print("\nALL TESTS PASSED")
