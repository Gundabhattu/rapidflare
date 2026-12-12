"""Deterministic PDF table extraction; no model or network calls."""
import argparse, json, math, re, zipfile
from collections import Counter
from pathlib import Path
import fitz
try:
    from artifact_tool import Workbook, SpreadsheetFile
except ImportError:
    Workbook = None
from portable import write_xlsx

def clean(s): return ' '.join((s or '').split())
NUM = r'-?\d[\d,]*(?:\.\d+)?'
UNITS = {'Memory':'GB','Onboard Storage':'GB','Max AI Performance (TOPS)':'TOPS','Max AI Performance, Super mode (TOPS)':'TOPS','Max FP4 AI Performance (TFLOPS)':'TFLOPS','Max FP32 TFLOPS':'TFLOPS','Max FP32 TFLOPS, Super mode':'TFLOPS','Max Power Consumption':'W','PoE Total Power Budget (W)':'W','Max Operating Temp (device)':'°C','Min Operating Temp (device)':'°C','Module Max TTP Temperature':'°C','Module Max Junction Temperature':'°C','Weight':'g'}
RANGES={'Power Envelope':'W','Power Envelope, Super mode':'W','Power Input':'V'}
RANGE_PATTERNS = {
    field: re.compile(rf'({NUM})\s*[–—-]\s*({NUM})\s*{re.escape(unit)}')
    for field, unit in RANGES.items()
}
UNIT_PATTERNS = {
    field: re.compile(rf'({NUM})\s*{re.escape(unit)}')
    for field, unit in UNITS.items()
}
NUMBER_PATTERN = re.compile(NUM)
NARRATIVE_RULES = (
    ('Maximum System Power without dGPU [W]', rf'\bup to ({NUM})\s*W without (?:a discrete GPU|dGPU)\b', True),
    ('Documented Lifecycle Horizon [year]', r'\blifecycle\s*\(until (\d{4})\)', True),
    ('Documented Memory ECC', r'\b(LPDDR\w* with ECC)\b', False),
    ('Product Part Number', r'\(P/N\s+([A-Z0-9]+(?:-[A-Z0-9]+)+)\)', False),
    ('CPU Architecture (narrative)', r'\b((?:dual-[A-Z0-9]+ \+ )?\d+-core\s+(?:Neoverse-[A-Z0-9]+|Cortex-[A-Z0-9]+|Carmel))\b', False),
    ('Dimensions Measurement Condition', r'\((height includes [^)]+)\)', False),
    ('PCIe Max Generation', r'\bPCIe\s+Gen\s*(\d+)\b', True),
    ('Documented AI Performance Qualifier', r'\b(\d[\d,]* (?:INT8 TOPS|FP4 TFLOPS)\s*\(sparse\))', False),
)

def number(s):
    n=float(s.replace(',','')); return int(n) if n.is_integer() else n

def narrative_specs(title, description):
    # The opening product clause identifies its own SKU. A later clause may cite a different product's SKU.
    opening = re.split(r';|(?<=\.)\s+', description, maxsplit=1)[0]
    for field, pattern, numeric in NARRATIVE_RULES:
        text = description
        if field == 'Product Part Number':
            match = re.match(r'^([^()]*)\(P/N\s+', opening, re.IGNORECASE)
            if not match or re.search(r'\b(?:based on|compatible with|separate from|use)\b', match[1], re.IGNORECASE):
                continue
            text = opening
        matches = list(re.finditer(pattern, text, re.IGNORECASE))
        if len({match[1].casefold() for match in matches}) > 1:
            raise ValueError(f'Conflicting narrative values for {title}: {field}')
        if matches:
            match = matches[0]
            yield field, number(match[1]) if numeric else match[1], match[0]

def extract(paths, open_pdf=fitz.open):
    products=[]; sources=[]; audit=[]
    for path in sorted(paths):
        row={}; count=0
        def put(field,value,raw,page,category):
            if field in row: raise ValueError(f'Duplicate {field} in {path.name}')
            row[field]=value; sources.append([row.get('Product',value),field,value,path.name,page,category,raw])
        try:
            doc = open_pdf(path)
        except (fitz.FileDataError, OSError) as error:
            raise ValueError(f'Cannot open PDF {path.name}: {error}') from error
        with doc:
            if not len(doc):
                raise ValueError(f'Empty PDF: {path.name}')
            lines = [clean(line) for line in doc[0].get_text().splitlines() if clean(line)]
            if len(lines) < 3 or lines[0] != 'Page 1' or 'Specifications' not in lines[2:]:
                raise ValueError(f'Unsupported title or specification heading: {path.name} page 1')
            title = lines[1]
            description = ' '.join(lines[2:lines.index('Specifications')])
            put('Product',title,title,1,'Identity')
            if description:
                put('Description',description,description,1,'Narrative')
            for i,p in enumerate(doc,1):
                tables=p.find_tables().tables
                if not tables: raise ValueError(f'No table: {path.name} page {i}')
                for table in tables:
                    data=table.extract()
                    if len(data) < 2 or [clean(x) for x in data[0]] != ['Spec type','Attribute','Value']:
                        raise ValueError(f'Empty or unsupported specification table: {path.name} page {i}')
                    for cells in data[1:]:
                        cat,field,raw=map(clean,cells)
                        if not all((cat,field,raw)): raise ValueError(f'Incomplete row {path.name}:{i}')
                        count+=1
                        if field in RANGES:
                            unit=RANGES[field]; m=RANGE_PATTERNS[field].fullmatch(raw)
                            if m:
                                low, high = map(number, m.groups())
                                if low > high:
                                    raise ValueError(f'Reversed range for {field}: {path.name} page {i}')
                                put(f'{field} min ({unit})',low,raw,i,cat)
                                put(f'{field} max ({unit})',high,raw,i,cat)
                                continue
                        if field in UNITS:
                            unit=UNITS[field]; m=UNIT_PATTERNS[field].fullmatch(raw)
                            if m: put(f'{field} [{unit}]',number(m[1]),raw,i,cat); continue
                        value=number(raw) if NUMBER_PATTERN.fullmatch(raw) else raw
                        put(field,value,raw,i,cat)
            if description:
                for field, value, evidence in narrative_specs(title, description):
                    if field not in row:
                        put(field,value,evidence,1,'Narrative')
                    elif row[field] != value:
                        raise ValueError(f'Conflicting table and narrative values for {field}: {path.name}')
            audit.append([title,path.name,len(doc),count,len(row),'Parsed; verify semantics'])
        products.append(row)
    if len({r['Product'] for r in products})!=len(products): raise ValueError('Duplicate product names')
    return products,sources,audit

def validate_inputs(paths, manifest):
    filenames = Counter(path.name for path in paths)
    duplicates = sorted(name for name, count in filenames.items() if count > 1)
    if duplicates:
        raise ValueError(f'Duplicate PDF filenames: {", ".join(duplicates)}')
    if manifest:
        expected = [line.strip() for line in manifest.read_text(encoding='utf-8-sig').splitlines() if line.strip()]
        if not expected or len(expected) != len(set(expected)):
            raise ValueError(f'Empty manifest or duplicate manifest entries: {manifest}')
        missing = sorted(set(expected) - filenames.keys())
        unexpected = sorted(filenames.keys() - set(expected))
        if missing or unexpected:
            raise ValueError(f'Input manifest mismatch. Missing: {", ".join(missing) or "none"}. Unexpected: {", ".join(unexpected) or "none"}.')
    if not filenames:
        raise ValueError('No PDFs found')

def validate_catalog(products, sources, audit):
    documents = {record[0]: record for record in audit}
    expected = {(row['Product'], field): value for row in products for field, value in row.items()}
    numeric_fields = {f'{field} [{unit}]' for field, unit in UNITS.items()}
    numeric_fields.update(f'{field} {bound} ({unit})' for field, unit in RANGES.items() for bound in ('min', 'max'))
    numeric_fields.update(field for field, _, numeric in NARRATIVE_RULES if numeric)
    actual = {}
    for product, field, value, filename, page, _, evidence in sources:
        key = product, field
        if key in actual or product not in documents or not evidence:
            raise ValueError(f'Duplicate or invalid evidence: {key}')
        if filename != documents[product][1] or not 1 <= page <= documents[product][2]:
            raise ValueError(f'Invalid source location: {key}, {filename} page {page}')
        if field in numeric_fields and (type(value) not in (int, float) or not math.isfinite(value)):
            raise ValueError(f'Expected a finite numeric value: {key}')
        actual[key] = value
    if not expected or actual != expected:
        raise ValueError('Product values and source evidence do not reconcile')
    for product in products:
        name = product['Product']
        if documents[name][4] != len(product):
            raise ValueError(f'Extraction audit value count does not match product: {name}')

def catalog_columns(products):
    preferred=['Product','Device Type','Manufacturer','Compute Platforms','Compute Module Families','Compute Modules','Memory [GB]','Memory Type','Max AI Performance (TOPS) [TOPS]','Max AI Performance, Super mode (TOPS) [TOPS]','Max FP4 AI Performance (TFLOPS) [TFLOPS]','Power Envelope min (W)','Power Envelope max (W)','Power Envelope, Super mode max (W)','Max Power Consumption [W]','Min Operating Temp (device) [°C]','Max Operating Temp (device) [°C]','Lifecycle Status']
    keys=set().union(*(r.keys() for r in products)); cols=[k for k in preferred if k in keys]+sorted(keys-set(preferred)-{'Description'})+['Description']
    return cols

def export_public_catalog(products,sources,audit):
    source_headers=['Product','Field','Value','PDF','Page','Category','Raw evidence']
    source_records=[]
    for i,row in enumerate(sources,1):
        record=dict(zip(source_headers,row)); record['id']=i; source_records.append(record)
    cols=catalog_columns(products)
    catalog={'products':products,'fields':cols,'sources':source_records,'stats':{'products':len(products),'sources':len(sources),'rows':sum(row[3] for row in audit),'fields':len(cols)}}
    path=Path(__file__).resolve().parent/'public'/'catalog.json'
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('w',encoding='utf-8') as f: json.dump(catalog,f,ensure_ascii=False,separators=(',',':'),allow_nan=False)

def export(products,sources,audit,output):
    cols=catalog_columns(products)
    if Workbook is None:
        return write_xlsx(output, [("Products",[cols]+[[r.get(k) for k in cols] for r in products]),("Sources",[["Product","Field","Value","PDF","Page","Category","Raw evidence"]]+sources),("Extraction audit",[["Product","PDF","Pages","Table rows","Catalog values","Status"]]+audit),("Coverage",[["Field","Products populated","Products missing"]]+[[k,sum(k in r for r in products),sum(k not in r for r in products)] for k in cols])])
    wb=Workbook.create()
    def sheet(name,headers,rows):
        s=wb.worksheets.add(name); rng=s.get_range_by_indexes(0,0,len(rows)+1,len(headers)); rng.values=[headers]+rows
        head=s.get_range_by_indexes(0,0,1,len(headers)); head.format={'fill':'#173B45','font':{'bold':True,'color':'#FFFFFF'},'wrap_text':True,'row_height':44}
        rng.format.column_width=23; s.get_range_by_indexes(0,0,len(rows)+1,1).format.column_width=36
        rng.format.wrap_text=True; s.freeze_panes.freeze_rows(1); s.tables.add(rng.address.split('!')[-1],True,name.replace(' ','')+'Table')
        return s
    sheet('Products',cols,[[r.get(k) for k in cols] for r in products]); sheet('Sources',['Product','Field','Value','PDF','Page','Category','Raw evidence'],sources); sheet('Extraction audit',['Product','PDF','Pages','Table rows','Catalog values','Status'],audit)
    sheet('Coverage',['Field','Products populated','Products missing'],[[k,sum(k in r for r in products),sum(k not in r for r in products)] for k in cols]); SpreadsheetFile.export_xlsx(wb).save(str(output))

def main():
    p=argparse.ArgumentParser(); p.add_argument('--input',required=True); p.add_argument('--output',default='catalog.xlsx')
    p.add_argument('--manifest',type=Path,help='Require exactly the PDF filenames listed in this text file')
    a=p.parse_args(); path=Path(a.input)
    if path.suffix.lower() == '.zip':
        with zipfile.ZipFile(path) as archive:
            members = {}
            for entry in archive.infolist():
                member = Path(entry.filename)
                if entry.is_dir() or member.suffix.lower() != '.pdf':
                    continue
                filename = Path(member.name)
                if filename in members:
                    raise ValueError(f'Duplicate PDF filename in ZIP: {filename}')
                members[filename] = entry
            validate_inputs(members, a.manifest)

            def open_member(filename):
                return fitz.open(stream=archive.read(members[filename]), filetype='pdf')

            products, sources, audit = extract(members, open_member)
    else:
        paths = [file for file in path.rglob('*') if file.is_file() and file.suffix.lower() == '.pdf']
        validate_inputs(paths, a.manifest)
        products, sources, audit = extract(paths)

    validate_catalog(products, sources, audit)
    export(products, sources, audit, a.output)
    export_public_catalog(products, sources, audit)
    print(f'{len(products)} products; {len(sources)} sourced values; {sum(r[3] for r in audit)} table rows')
if __name__=='__main__':
    try:
        main()
    except (ValueError, OSError, zipfile.BadZipFile) as error:
        raise SystemExit(f'Ingestion failed: {error}') from error
