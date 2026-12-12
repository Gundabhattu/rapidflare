"""Portable OOXML writer using only Python standard library."""
from xml.sax.saxutils import escape
from zipfile import ZipFile, ZIP_DEFLATED

def col(n):
    s=''; n+=1
    while n: n,r=divmod(n-1,26); s=chr(65+r)+s
    return s

def write_xlsx(output,sheets):
    ns='http://schemas.openxmlformats.org/spreadsheetml/2006/main'; rel='http://schemas.openxmlformats.org/officeDocument/2006/relationships'; pkg='http://schemas.openxmlformats.org/package/2006/relationships'
    with ZipFile(output,'w',ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml','<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'+''.join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' for i in range(1,len(sheets)+1))+'</Types>')
        z.writestr('_rels/.rels',f'<Relationships xmlns="{pkg}"><Relationship Id="rId1" Type="{rel}/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        z.writestr('xl/workbook.xml',f'<workbook xmlns="{ns}" xmlns:r="{rel}"><sheets>'+''.join(f'<sheet name="{escape(name)}" sheetId="{i}" r:id="rId{i}"/>' for i,(name,_) in enumerate(sheets,1))+'</sheets></workbook>')
        z.writestr('xl/_rels/workbook.xml.rels',f'<Relationships xmlns="{pkg}">'+''.join(f'<Relationship Id="rId{i}" Type="{rel}/worksheet" Target="worksheets/sheet{i}.xml"/>' for i in range(1,len(sheets)+1))+'</Relationships>')
        for i,(name,rows) in enumerate(sheets,1):
            out=[f'<worksheet xmlns="{ns}"><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols><col min="1" max="1" width="36" customWidth="1"/><col min="2" max="{len(rows[0])}" width="24" customWidth="1"/></cols><sheetData>']
            for j,row in enumerate(rows,1):
                out.append(f'<row r="{j}">')
                for k,v in enumerate(row):
                    if v is None: continue
                    addr=f'{col(k)}{j}'
                    out.append(f'<c r="{addr}"><v>{v}</v></c>' if isinstance(v,(int,float)) else f'<c r="{addr}" t="inlineStr"><is><t>{escape(str(v))}</t></is></c>')
                out.append('</row>')
            out.append(f'</sheetData><autoFilter ref="A1:{col(len(rows[0])-1)}{len(rows)}"/></worksheet>'); z.writestr(f'xl/worksheets/sheet{i}.xml',''.join(out))
