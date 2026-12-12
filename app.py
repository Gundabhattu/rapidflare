"""Local Rapidflare demo. Run: py app.py. Uses the local Excel catalog."""
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import argparse, json, re, webbrowser
from urllib.parse import urlsplit
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent
RAM='Memory [GB]'; TOPS='Max AI Performance (TOPS) [TOPS]'; SUPER='Max AI Performance, Super mode (TOPS) [TOPS]'; POWER='Power Envelope max (W)'; P_MIN='Power Envelope min (W)'; SP_MAX='Power Envelope, Super mode max (W)'; SP_MIN='Power Envelope, Super mode min (W)'; TMIN='Min Operating Temp (device) [°C]'; TMAX='Max Operating Temp (device) [°C]'; LIFE='Lifecycle Status'; DEVICE='Device Type'; PLATFORM='Compute Platforms'; FP4='Max FP4 AI Performance (TFLOPS) [TFLOPS]'
OVERVIEW=[RAM,'Memory Type',TOPS,SUPER,FP4,P_MIN,POWER,SP_MIN,SP_MAX,'Max Power Consumption [W]','Memory Bandwidth (GB/s)',LIFE]
RAIL=['Manufacturer','Application Domains','Cooling','GMSL Camera Inputs','PoE Port Count',TMIN,TMAX,'Operating Temp Condition','Power Input min (V)','Power Input max (V)','Certifications',LIFE]
QUESTIONS=[
'What memory and AI performance does Jetson Orin NX 16GB offer in base and Super modes?',
'Compare Jetson AGX Orin 32GB and 64GB for an AI design.',
'Which Jetson system-on-modules have at least 16 GB RAM and a listed base power envelope maximum of 30 W or less?',
'We need a fanless railway edge computer with four GMSL cameras, two PoE ports and operation from -20 to 60°C. What fits?',
'Can you guarantee delivery of 500 EAC-2100 units next month?']

def norm(s): return re.sub(r'[^a-z0-9]+',' ',str(s).lower()).strip()
def number(v): return isinstance(v,(float,int)) and not isinstance(v,bool)
class Catalog:
    def __init__(self,path):
        w=load_workbook(path,data_only=True,read_only=True)
        try:
            def records(sheet):
                rows=iter(w[sheet].values); h=next(rows); return [dict(zip(h,r)) for r in rows if r[0] is not None]
            self.products=records('Products'); self.sources=records('Sources'); self.audit=records('Extraction audit')
        finally: w.close()
        self.fields=list(self.products[0]); self.by_name={p['Product']:p for p in self.products}; self.evidence={}
        for i,s in enumerate(self.sources,1):
            k=(s['Product'],s['Field']); assert k not in self.evidence, f'Duplicate evidence: {k}'
            self.evidence[k]={**s,'id':i}
        vals={(p['Product'],k):v for p in self.products for k,v in p.items() if v is not None and v!=''}
        if vals!={k:s['Value'] for k,s in self.evidence.items()}: raise ValueError('Catalog and Sources values differ. Re-run ingestion.')
        if len(self.by_name)!=len(self.products) or not all(s['PDF'] and isinstance(s['Page'],int) and s['Page']>=1 for s in self.sources): raise ValueError('Invalid product identities or PDF references.')
    def data(self): return {'products':self.products,'fields':self.fields,'sources':list(self.evidence.values()),'stats':{'products':len(self.products),'sources':len(self.sources),'rows':sum(a['Table rows'] for a in self.audit),'fields':len(self.fields)},'questions':QUESTIONS}
    def result(self,names,fields,message,mode='Catalog',notes=None):
        fields=list(dict.fromkeys(fields)); names=list(dict.fromkeys(names)); rows=[]
        for name in names:
            p=self.by_name[name]; cells=[]
            for f in fields:
                s=self.evidence.get((name,f)); cells.append({'value':p.get(f),'source':s})
            rows.append({'product':name,'identity':self.evidence[(name,'Product')],'cells':cells})
        return {'message':message,'fields':fields,'rows':rows,'notes':notes or [],'mode':mode}
    def names_in(self,q):
        nq=norm(q); matched=[]; occupied=[]
        for name in sorted(self.by_name,key=len,reverse=True):
            for m in re.finditer(r'(?<!\w)'+re.escape(norm(name))+r'(?!\w)',nq):
                if not any(m.start()<b and m.end()>a for a,b in occupied): matched.append(name); occupied.append((m.start(),m.end())); break
        # Common comparison shorthand: "AGX Orin 32GB and 64GB"
        if 'agx orin' in nq:
            for n in ('Jetson AGX Orin 32GB','Jetson AGX Orin 64GB'):
                if norm(n).split()[-1] in nq.split() and n not in matched and n in self.by_name: matched.append(n)
        if not matched:
            for n in self.by_name:
                if any(re.search(r'\b'+re.escape(norm(alias))+r'\b',nq) for alias in ([n.split(' - ')[0]] if ' - ' in n else [])): matched.append(n)
        if 'compare' in nq or 'versus' in nq or ' vs ' in f' {nq} ':
            for p in self.products:
                family=p.get('Compute Module Families')
                if family and norm(family) in nq and not any(norm(family) in norm(x) for x in matched) and p.get(DEVICE)=='System-on-Module': matched.append(p['Product'])
        return matched
    def apply(self,filters,names=None):
        ps=self.products if not names else [self.by_name[n] for n in names]
        def passes(p,f,op,v):
            x=p.get(f)
            if x is None or x=='': return False
            if op=='eq': return str(x).casefold()==str(v).casefold() if not number(x) or not number(v) else x==v
            if op=='contains': return str(v).casefold() in str(x).casefold()
            if not number(x) or not number(v): return False
            return {'gte':lambda:x>=v,'lte':lambda:x<=v,'gt':lambda:x>v,'lt':lambda:x<v}[op]()
        return [p['Product'] for p in ps if all(passes(p,*f) for f in filters)]
    def ask(self,q):
        q=q.strip(); l=q.lower().replace('−','-').replace('–','-'); l=re.sub(r'\b(four|two|three|one|five|six)\b',lambda m:str({'one':1,'two':2,'three':3,'four':4,'five':5,'six':6}[m[0]]),l)
        if not q: return self.result([],[],'Enter a product question.')
        if re.search(r'\b(deliver\w*|shipping|ship|stock|availability|lead time|pricing|price|quote|cost|purchase)\b',l): return self.result([],[],'The supplied catalog does not contain live inventory, pricing or delivery commitments. Contact Sales for a current quotation and availability confirmation.',notes=['No supporting commercial data in the supplied workbook.'])
        names=self.names_in(q); compare=bool(re.search(r'\b(compare|comparison|vs|versus|difference)\b',l))
        if compare:
            if len(names)<2: return self.result([],[],'Please specify two or more exact product names, or use the Compare tab.')
            return self.result(names,OVERVIEW,'Side-by-side comparison of the listed specifications.',notes=['Base and Super maxima are separate; TOPS and FP4 TFLOPS are not interchangeable. Missing values are not zero. Benchmark your workload before selecting.'])
        filters=[]; fields=[]; notes=[]
        if re.search(r'\b(eol|end.of.life|discontinued)\b',l):
            if not names or re.search(r'\b(which|list|all)\b',l): filters.append((LIFE,'eq','EOL'))
            fields.append(LIFE); notes.append('Only explicitly listed EOL status is treated as end-of-life; unknown is not active.')
        if 'system-on-module' in l or 'system on module' in l or re.search(r'\bsoms?\b',l): filters.append((DEVICE,'eq','System-on-Module')); fields.append(DEVICE)
        if 'jetson' in l and not names: filters.append((PLATFORM,'eq','NVIDIA Jetson')); fields.append(PLATFORM)
        if 'igx' in l and not names: filters.append((PLATFORM,'eq','NVIDIA IGX')); fields.append(PLATFORM)
        if 'fanless' in l: filters.append(('Cooling','contains','fanless')); fields.append('Cooling')
        if 'railway' in l or 'railroad' in l: filters.append(('Application Domains','contains','railway')); fields+=['Application Domains','Certifications','Manufacturer']
        def op_from(before,after):
            if re.search(r'(at least|minimum(?: of)?|>=|no less than|not less than|≥)\s*$',before) or re.match(r'\s*(or more|and above|or higher|\+)',after): return 'gte'
            if re.search(r'(at most|maximum(?: of)?|max(?:imum)?(?: of)?|up to|<=|no more than|not more than|≤)\s*$',before) or re.match(r'\s*(or less|or lower|and below)',after): return 'lte'
            if re.search(r'(more than|over|above|>)\s*$',before): return 'gt'
            if re.search(r'(less than|under|below|<)\s*$',before): return 'lt'
            return 'eq'
        # Exclude capacity embedded in product names; treat separately as identity, not filter.
        filter_l=l
        for n in names: filter_l=re.sub(re.escape(n.lower()),' ',filter_l)
        for m in re.finditer(r'(?<![\w.])(\d+(?:\.\d+)?)\s*(gb|tops|w)(?!\w)',filter_l):
            unit=m[2]; before=filter_l[max(0,m.start()-70):m.start()]; after=filter_l[m.end():]; op=op_from(before,after)
            if unit=='gb':
                if 'storage' in l and not re.search(r'\b(ram|memory)\b',l): f='Onboard Storage [GB]'
                elif re.search(r'\b(ram|memory)\b',l) or op!='eq': f=RAM
                else: continue
            elif unit=='tops': f=SUPER if 'super' in l else TOPS
            else:
                if not re.search(r'\b(power|watt\w*|consumption|envelope)\b',l): continue
                if 'consumption' in l or 'system power' in l: f='Max Power Consumption [W]'
                elif 'super' in l and 'base' not in l: f=SP_MAX
                elif 'base' in l or 'envelope' in l or any(x[0]==DEVICE for x in filters): f=POWER
                else: return self.result([],[],'Do you mean module base power envelope, Super-mode power envelope, or maximum system power consumption? These are different catalog fields.')
                if op=='eq': return self.result([],[],'Please specify whether the wattage is an exact requirement or an upper/lower bound (for example, base power envelope at most 30 W).')
            filters.append((f,op,float(m[1]))); fields.append(f)
        for pat,f in [(r'(\d+)\s*gmsl','GMSL Camera Inputs'),(r'(\d+)\s*poe','PoE Port Count')]:
            m=re.search(pat,l)
            if m: filters.append((f,'gte',int(m[1]))); fields.append(f)
        if re.search(r'\bpoe\b',l) and 'PoE Port Count' not in fields: filters.append(('PoE','eq','Yes')); fields.append('PoE')
        temp=re.search(r'(-?\d+)\s*(?:°\s*c)?\s*(?:to|through)\s*(-?\d+)\s*°?\s*c\b',l)
        if temp: filters.extend([(TMIN,'lte',int(temp[1])),(TMAX,'gte',int(temp[2]))]); fields += [TMIN,TMAX,'Operating Temp Condition']
        else:
            m=re.search(r'(-?\d+)\s*°\s*c\b',l)
            if m: filters.extend([(TMIN,'lte',int(m[1])),(TMAX,'gte',int(m[1]))]); fields += [TMIN,TMAX,'Operating Temp Condition']
        if re.search(r'\b(memory|ram)\b',l): fields += [RAM,'Memory Type']
        if re.search(r'\b(performance|tops|ai performance)\b',l): fields += [TOPS,SUPER,FP4,'AI Performance Basis']
        if re.search(r'\b(base|super|power|watt\w*)\b',l) and not temp: fields += [P_MIN,POWER,SP_MIN,SP_MAX] if 'consumption' not in l else ['Max Power Consumption [W]']
        if 'railway' in l: fields += RAIL; notes.append('Confirm temperature conditions, camera compatibility, certifications for the target installation and workload performance before design-in.')
        for aliases,f in [(['storage'],'Onboard Storage [GB]'),(['certification'],'Certifications'),(['cooling'],'Cooling'),(['dimensions','size'],'Dimensions'),(['bandwidth'],'Memory Bandwidth (GB/s)'),(['manufacturer'],'Manufacturer'),(['usb'],'USB Ports'),(['ethernet'],'Ethernet Ports'),(['temperature'],TMAX),(['gpu'],'GPU Architecture'),(['cpu'],'CPU Cores')]:
            if any(a in l for a in aliases): fields.append(f)
        if not filters and not names:
            if 'all products' in l or 'list products' in l: return self.result(list(self.by_name),[DEVICE,PLATFORM,RAM,LIFE],'All catalog products.')
            return self.result([],[],'I could not map that question to a supported offline catalog query. Try an exact product name, a comparison, RAM/TOPS/power filter, EOL, or use Catalog Explorer. Enable optional AI mode for broader questions.')
        if not filters and names and not fields:
            return self.result(names,[f for f in self.fields if f!='Product' and any(self.by_name[n].get(f) is not None for n in names)],'Product specification sheet. Unrecognized requests are not inferred.',notes=['See the listed fields and evidence; for an unlisted specification contact Applications Engineering.'])
        # Product lookup requests should not discard the named product for missing categorical facts.
        lookup=bool(names and not re.search(r'\b(which|find|recommend|shortlist|meet|fits?|at least|at most|under|or less|or more)\b',l))
        matched=names if lookup else self.apply(filters,names)
        if filters and not lookup:
            notes.insert(0,'Applied: '+'; '.join(f'{f} {op} {v:g}' if number(v) else f'{f} {op} {v}' for f,op,v in filters)+'. Unknown values do not qualify.')
        if POWER in fields and filters: fields += [SP_MAX,TOPS]; notes.append('A base-mode power match does not imply a Super-mode match.')
        if TMAX in fields: notes.append('Device operating temperature is not module junction or TTP temperature; check the listed operating conditions.')
        if not matched: return self.result([],[],'No catalog products satisfy all recognized constraints. Missing values were excluded.',notes=notes)
        return self.result(matched,list(dict.fromkeys(fields+[LIFE])),f'{len(matched)} product{"s" if len(matched)!=1 else ""} '+('matched the documented constraints.' if filters and not lookup else 'with listed specifications.'),notes=notes)

class Handler(BaseHTTPRequestHandler):
    def send_data(self,data,code=200,mime='application/json; charset=utf-8'):
        b=data if isinstance(data,bytes) else json.dumps(data,ensure_ascii=False).encode() if mime.startswith('application/json') else data
        self.send_response(code); self.send_header('Content-Type',mime); self.send_header('Content-Length',str(len(b))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        p=urlsplit(self.path).path
        if p in ('/api/catalog', '/catalog.json'): return self.send_data(self.server.catalog.data())
        assets={'/':('index.html','text/html; charset=utf-8'),'/style.css':('style.css','text/css; charset=utf-8'),'/app.js':('app.js','text/javascript; charset=utf-8')}
        if p in assets:
            name,mime=assets[p]; return self.send_data((ROOT/'public'/name).read_bytes(),mime=mime)
        self.send_data({'error':'Not found'},404)
    def do_POST(self):
        if urlsplit(self.path).path!='/api/ask': return self.send_data({'error':'Not found'},404)
        try:
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<=20000: raise ValueError('Invalid request size.')
            body=json.loads(self.rfile.read(size))
            if not isinstance(body, dict): raise ValueError('Expected a JSON object.')
            q=body.get('question','')
            if not isinstance(q,str) or len(q)>2000: raise ValueError('Invalid question.')
            self.send_data(self.server.catalog.ask(q))
        except (ValueError,TypeError,KeyError) as e: self.send_data({'error':str(e)},400)
        except Exception: self.send_data({'error':'Unexpected server error. Check the terminal.'},500)

def main():
    p=argparse.ArgumentParser(); p.add_argument('--catalog',type=Path,default=ROOT/'catalog.xlsx'); p.add_argument('--port',type=int,default=8501); p.add_argument('--no-browser',action='store_true'); a=p.parse_args()
    catalog=Catalog(a.catalog); server=ThreadingHTTPServer(('127.0.0.1',a.port),Handler); server.catalog=catalog
    url=f'http://127.0.0.1:{server.server_port}'; print(f'Loaded {len(catalog.products)} products and {len(catalog.sources)} sources.\nOpen {url}\nPress Ctrl+C to stop.',flush=True)
    if not a.no_browser: webbrowser.open(url)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()

if __name__=='__main__': main()
