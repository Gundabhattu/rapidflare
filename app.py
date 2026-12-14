"""Local Rapidflare demo. Run: py app.py. Uses the local Excel catalog."""
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import argparse, json, re, webbrowser
from operator import ge, gt, le, lt
from urllib.parse import urlsplit
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent
NUMERIC_COMPARISONS = {'gte': ge, 'lte': le, 'gt': gt, 'lt': lt}
RAM='Memory [GB]'; TOPS='Max AI Performance (TOPS) [TOPS]'; SUPER='Max AI Performance, Super mode (TOPS) [TOPS]'; POWER='Power Envelope max (W)'; P_MIN='Power Envelope min (W)'; SP_MAX='Power Envelope, Super mode max (W)'; SP_MIN='Power Envelope, Super mode min (W)'; TMIN='Min Operating Temp (device) [°C]'; TMAX='Max Operating Temp (device) [°C]'; LIFE='Lifecycle Status'; DEVICE='Device Type'; PLATFORM='Compute Platforms'; FP4='Max FP4 AI Performance (TFLOPS) [TFLOPS]'
SYSTEM_POWER='Max Power Consumption [W]'
MEMORY_BANDWIDTH='Memory Bandwidth (GB/s)'
SUPER_BANDWIDTH='Memory Bandwidth, Super mode (GB/s)'
POWER_WITHOUT_DGPU='Maximum System Power without dGPU [W]'
BASE_POWER_FIELDS={P_MIN,POWER}
SUPER_POWER_FIELDS={SP_MIN,SP_MAX}
LIMIT_CLAUSE=re.compile(r'[;?!]|,\s+|\b(?:and|or)\b(?!\s+(?:less|more|lower|higher|equal|above|below|up)\b)')
NUMBER_UNIT=re.compile(r'(?<![\w.])(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)\s*(gb|tflops|tops|kw|w(?:atts?)?|v(?:olts?)?)\b')
POWER_RANGE=re.compile(r'\b(?:between|from)\s+(\d+(?:\.\d+)?)\s*(kw|w(?:atts?)?)?\s+(?:and|to|through)\s+(\d+(?:\.\d+)?)\s*(kw|w(?:atts?)?)\b')
CURRENT_REQUIREMENT=re.compile(r'\b\d+(?:\.\d+)?\s*(?:ma|a|amps?|amperes?)\b')
GPU_CONFIGURATION=re.compile(r'\b(?:dgpu|discrete gpu)\b')
POWER_CONFIGURATION_UNKNOWN='The supplied catalog does not establish that power measurement for the requested GPU configuration and scope.'
POWER_RANGE_CLARIFICATION='Specify whether the wattage range applies to the minimum or maximum module power envelope.'
POWER_CLARIFICATION='Do you mean a module base power envelope, Super-mode power envelope, or maximum system power consumption? Specify any operating condition.'
OVERVIEW=[RAM,'Memory Type',TOPS,SUPER,FP4,P_MIN,POWER,SP_MIN,SP_MAX,'Max Power Consumption [W]','Memory Bandwidth (GB/s)',LIFE]
RAIL=['Manufacturer','Application Domains','Cooling','GMSL Camera Inputs','PoE Port Count',TMIN,TMAX,'Operating Temp Condition','Power Input min (V)','Power Input max (V)','Certifications',LIFE]
QUESTIONS=[
    "What memory and AI performance does the Jetson Orin NX 16GB offer in Base and Super modes?",
    "Compare Jetson AGX Orin 32GB and Jetson AGX Orin 64GB in terms of AI performance, memory capacity, memory bandwidth and power consumption.",
    "Which Jetson modules offer at least 100 TOPS of AI performance and at least 16GB of RAM?",
    "I am building an industrial edge AI vision system that requires fanless operation, at least 16GB of RAM and reliable operation in an industrial environment. Which products would you recommend and why?",
    "What is the current purchase price and delivery lead time of the Jetson AGX Thor T5000 in India?"
]

def norm(s): return re.sub(r'[^a-z0-9]+',' ',str(s).lower()).strip()
def number(v): return isinstance(v,(float,int)) and not isinstance(v,bool)

def operating_modes(text):
    return {('super' if word=='super' else 'base') for word in re.findall(r'\b(base|standard|super)\b',text)}

def power_limit_field(clause):
    modes=operating_modes(clause)
    if re.search(r'\b(?:input voltage|power input|input power|poe|adapter|supply)\b',clause): return None
    module=bool(re.search(r"\bmodules?(?:'s)?\s+(?:(?:maximum|minimum|max|min|peak)\s+)?(?:power|draws?|consum\w*|envelope)\b|\bpower envelope\b",clause))
    system=bool(re.search(r"\b(?:systems?|system-level)(?:'s)?\s+(?:(?:maximum|minimum|max|min|total)\s+)?(?:power|draws?|consum\w*)\b",clause))
    lower=bool(re.search(r'\b(?:min(?:imum)?|lower (?:endpoint|bound))\s+(?:(?:base|standard|super)(?:[- ]mode)?\s+)?(?:(?:module|system)\s+)?(?:power|envelope)\b|\b(?:power|envelope)\s+(?:min(?:imum)?|lower (?:endpoint|bound))\b',clause))
    if module and system: return None
    if re.search(r'\b(?:without|no)\s+(?:a\s+)?(?:dgpu|discrete gpu)\b',clause):
        return POWER_WITHOUT_DGPU if not (modes or module or lower) else None
    if re.search(r'\b(?:with|including)\s+(?:a\s+)?(?:dgpu|discrete gpu)\b',clause): return None
    if system or (not module and re.search(r'\b(?:power consumption|power draw|consumes?)\b',clause)):
        return SYSTEM_POWER if not (modes or lower) else None
    if len(modes)>1: return None
    if modes=={'super'}: return SP_MIN if lower else SP_MAX
    if modes=={'base'} or module: return P_MIN if lower else POWER
    return None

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
        # Names are fixed until the server reloads the workbook. Prefer the longest exact match.
        self.name_patterns = [
            (name, re.compile(r'(?<!\w)' + re.escape(norm(name)) + r'(?!\w)'))
            for name in sorted(self.by_name, key=len, reverse=True)
        ]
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
        for name, pattern in self.name_patterns:
            for m in pattern.finditer(nq):
                if not any(m.start()<b and m.end()>a for a,b in occupied): matched.append(name); occupied.append((m.start(),m.end())); break
        # Common comparison shorthand: "AGX Orin 32GB and 64GB"
        shorthand=re.search(r'\bagx orin (?:32gb|64gb) (?:and|vs|versus|or) (32gb|64gb)\b',nq)
        if shorthand:
            name=f'Jetson AGX Orin {shorthand[1].upper()}'
            if name not in matched and name in self.by_name: matched.append(name)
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
            return NUMERIC_COMPARISONS[op](x,v)
        return [p['Product'] for p in ps if all(passes(p,*f) for f in filters)]

    def specification_answer(self, name, fields):
        product = self.by_name[name]
        sentences = []
        if RAM in fields and number(product.get(RAM)):
            memory_type = f" of {product['Memory Type']}" if product.get('Memory Type') else ''
            sentences.append(f"{name} has {product[RAM]:g} GB{memory_type}.")
        if MEMORY_BANDWIDTH in fields and number(product.get(MEMORY_BANDWIDTH)):
            bandwidth = product[MEMORY_BANDWIDTH]
            if SUPER_BANDWIDTH in fields and number(product.get(SUPER_BANDWIDTH)):
                super_bandwidth = product[SUPER_BANDWIDTH]
                if super_bandwidth == bandwidth:
                    sentences.append(f'Listed memory bandwidth is {bandwidth:g} GB/s in both modes.')
                else:
                    sentences.append(f'Listed memory bandwidth is {bandwidth:g} GB/s in Base and {super_bandwidth:g} GB/s in Super mode.')
            else:
                sentences.append(f'Listed memory bandwidth is {bandwidth:g} GB/s.')
        if TOPS in fields and SUPER in fields:
            for label, performance, minimum, maximum in (
                ('Base mode' if number(product.get(SUPER)) else 'The catalog', TOPS, P_MIN, POWER),
                ('Super mode', SUPER, SP_MIN, SP_MAX),
            ):
                if not number(product.get(performance)):
                    continue
                power = ''
                if minimum in fields and maximum in fields and number(product.get(minimum)) and number(product.get(maximum)):
                    power = f' with a {product[minimum]:g}–{product[maximum]:g} W module power envelope'
                sentences.append(f'{label} lists up to {self.performance_label(name, performance)}{power}.')
            base, super_mode = product.get(TOPS), product.get(SUPER)
            if number(base) and base > 0 and number(super_mode) and super_mode > base:
                gain = (super_mode - base) / base
                sentences.append(f'Super mode raises the listed peak by {gain:.0%}. Actual workload performance and power draw can differ.')
        return ' '.join(sentences)

    def performance_label(self, name, field):
        value = self.by_name[name][field]
        if field == TOPS:
            evidence = self.evidence.get((name,'Documented AI Performance Qualifier'))
            pattern = r'([\d,]+) INT8 TOPS \(sparse\)'
        else:
            evidence = self.evidence.get((name,'Description'))
            pattern = r'([\d,]+) INT8 TOPS \(Super mode\)'
        match = re.search(pattern, evidence['Raw evidence'], re.IGNORECASE) if evidence else None
        if match and int(match[1].replace(',','')) == value:
            return f'{value:g} INT8 TOPS' + (' (sparse)' if field == TOPS else '')
        return f'{value:g} TOPS'

    def ask(self,q):
        q=q.strip(); l=q.lower().replace('−','-').replace('–','-'); l=re.sub(r'\b(four|two|three|one|five|six)\b',lambda m:str({'one':1,'two':2,'three':3,'four':4,'five':5,'six':6}[m[0]]),l)
        if not q: return self.result([],[],'Enter a product question.')
        names=self.names_in(q); compare=bool(re.search(r'\b(compare|comparison|vs|versus|difference)\b',l))
        if re.search(r'\b(deliver\w*|shipping|ship|stock|availability|lead time|pricing|price|quote|cost|purchase)\b',l):
            context=[]
            if names:
                context.append(f'for {names[0]}')
            region=re.search(r'\bin\s+([a-z][a-z .-]*)(?:[?.]|$)',l)
            if region:
                region_name=norm(region[1]).title()
                if region_name:
                    context.append(f'in {region_name}')
            suffix=f' {" ".join(context)}' if context else ''
            message=f'The supplied catalog does not contain current pricing, stock, or delivery lead times{suffix}. Contact Sales for a quote and delivery estimate.'
            notes = ['No supporting commercial data in the supplied workbook.']
            if names:
                identity = self.evidence[(names[0],'Product')]
                notes.append(f"{identity['PDF']}, p. {identity['Page']}, confirms the product identity.")
            notes.append('Include the quantity, delivery location, target date, and whether you need a module or a complete system.')
            return self.result([],[],message,notes=notes)
        if compare:
            if len(names)<2: return self.result([],[],'Please specify two or more exact product names, or use the Compare tab.')
            message = 'Side-by-side comparison of the listed specifications.'
            notes = ['Base and Super maxima are separate; TOPS and FP4 TFLOPS are not interchangeable. Missing values are not zero. Benchmark your workload before selecting.']
            if len(names) == 2 and re.search(r'\b(?:ram|memory)\b',l) and re.search(r'\b(?:performance|tops)\b',l):
                first, second = (self.by_name[name] for name in names)
                if all(number(product.get(field)) for product in (first, second) for field in (RAM, TOPS)):
                    message = (f"{names[0]} lists {first[RAM]:g} GB of RAM and {self.performance_label(names[0],TOPS)}. "
                               f"{names[1]} lists {second[RAM]:g} GB and {self.performance_label(names[1],TOPS)}.")
                    if number(first.get(MEMORY_BANDWIDTH)) and first[MEMORY_BANDWIDTH] == second.get(MEMORY_BANDWIDTH):
                        message += f" Both list {first[MEMORY_BANDWIDTH]:g} GB/s memory bandwidth."
                    if number(first.get(SUPER)) != number(second.get(SUPER)):
                        published, unlisted = (names if number(first.get(SUPER)) else names[::-1])
                        notes.append(f"{published} lists {self.performance_label(published,SUPER)} in Super mode. "
                                     f"The catalog has no Super-mode TOPS value for {unlisted}.")
            if re.search(r'\bpower\b',l):
                notes.append('Module power envelopes describe the modules. Use documented system power values to assess complete-system draw.')
            return self.result(names,OVERVIEW,message,notes=notes)
        filters=[]; fields=[]; notes=[]
        fanless = bool(re.search(r'\bfanless\b',l))
        industrial = fanless and bool(re.search(r'\bindustrial(?:-grade)?\s+(?:fanless\s+)?(?:environment|edge|vision|systems?|applications?|computers?|deployment)\b',l))
        vision = fanless and bool(re.search(r'\bvision\b',l))
        system_cooling = industrial or bool(re.search(r'\b(?:systems?(?![\s-]+on[\s-]+modules?)|computers?)\b',l))
        active = bool(re.search(r'\bactive (?:fanless )?(?:products?|models?|systems?|modules?)\b|\blifecycle status (?:is )?active\b|\b(?:must be active|still active|in production|non[- ]eol|not eol|not discontinued)\b',l))
        if fanless and re.search(r'\bactive\s+(?:(?:industrial|fanless|edge)\s+)+(?:products?|models?|systems?|modules?|computers?)\b',l):
            active = True
        if not active and re.search(r'\b(eol|end.of.life|discontinued)\b',l):
            if not names or re.search(r'\b(which|list|all)\b',l): filters.append((LIFE,'eq','EOL'))
            fields.append(LIFE); notes.append('Only explicitly listed EOL status is treated as end-of-life; unknown is not active.')
        if active:
            filters.append((LIFE,'eq','Active')); fields.append(LIFE)
            if fanless: notes.append('Active status must be documented. EOL and unlisted lifecycle status do not meet this requirement.')
        if re.search(r'\b(?:system[\s-]+on[\s-]+modules?|soms?|(?:jetson|igx) modules?)\b',l): filters.append((DEVICE,'eq','System-on-Module')); fields.append(DEVICE)
        if re.search(r'\bboard kits?\b',l): filters.append((DEVICE,'eq','Board Kit')); fields.append(DEVICE)
        if not names and re.search(r'\bdeveloper kits?\b',l): filters.append((DEVICE,'eq','Developer Kit')); fields.append(DEVICE)
        if 'jetson' in l and not names: filters.append((PLATFORM,'eq','NVIDIA Jetson')); fields.append(PLATFORM)
        if 'igx' in l and not names: filters.append((PLATFORM,'eq','NVIDIA IGX')); fields.append(PLATFORM)
        if fanless: fields.append('Cooling')
        if industrial: fields += [DEVICE,TMIN,TMAX,'Operating Temp Condition','IP Rating','Shock Rating','Vibration Rating','Application Domains','Compute Modules']
        if 'railway' in l or 'railroad' in l: filters.append(('Application Domains','contains','railway')); fields+=['Application Domains','Certifications','Manufacturer']
        def op_from(before,after):
            if re.search(r'(at least|minimum(?: of)?|>=|no less than|not less than|greater than or equal to|≥)\s*$',before) or re.match(r'\s*(or more|and above|or higher|\+)',after): return 'gte'
            if re.search(r'(at most|maximum(?: of)?|max(?:imum)?(?: of)?|up to|<=|no more than|not more than|less than or equal to|≤)\s*$',before) or re.match(r'\s*(or less|or lower|and below)',after): return 'lte'
            if re.search(r'(more than|greater than|over|above|>)\s*$',before): return 'gt'
            if re.search(r'(less than|lower than|under|below|<)\s*$',before): return 'lt'
            return 'eq'
        # Exclude capacity embedded in product names; treat separately as identity, not filter.
        filter_l=l
        for n in names: filter_l=re.sub(re.escape(n.lower()),' ',filter_l)
        filter_l=re.sub(r'(\d)\s+(base|standard|super)(?:\s+mode)?\s+tops\b',r'\1 tops \2 mode',filter_l)
        if CURRENT_REQUIREMENT.search(filter_l) and re.search(r'\b(?:current|draw|input|voltage|supply|amps?|amperes?)\b',filter_l):
            return self.result([],[],'The catalog does not document input current for this filter. Voltage and wattage cannot establish an amperage match.')
        limits=[]
        for match in POWER_RANGE.finditer(filter_l):
            low,low_unit,high,high_unit=match.groups()
            before=LIMIT_CLAUSE.split(filter_l[:match.start()])[-1]
            after=LIMIT_CLAUSE.split(filter_l[match.end():],maxsplit=1)[0]
            clause=before+' '+after
            if power_limit_field(clause) in BASE_POWER_FIELDS|SUPER_POWER_FIELDS and not re.search(r'\b(?:min(?:imum)?|max(?:imum)?|(?:lower|upper) (?:endpoint|bound))\b',clause):
                return self.result([],[],POWER_RANGE_CLARIFICATION)
            limits.extend([(low_unit or high_unit,'gte',float(low),clause),(high_unit,'lte',float(high),clause)])
        filter_l=POWER_RANGE.sub(' ',filter_l)
        for m in NUMBER_UNIT.finditer(filter_l):
            before=LIMIT_CLAUSE.split(filter_l[:m.start()])[-1]
            after=LIMIT_CLAUSE.split(filter_l[m.end():],maxsplit=1)[0]
            unit=m[2]
            operator=op_from(before,after)
            if (unit=='kw' or unit.startswith('w')) and operator=='eq' and re.search(r'\b(?:max|maximum)\b.*\bof\s*$',before):
                operator='lte'
            limits.append((unit,operator,float(m[1].replace(',','')),before+' '+after))
        if len(limits)>1 and re.search(r'\bor\b(?!\s+(?:less|more|higher|lower|equal)\b)',filter_l):
            return self.result([],[],'Alternative numeric filters are ambiguous here. Please ask for one set of constraints at a time.')
        selected_power=set()
        for unit,op,value,clause in limits:
            if unit=='kw' or unit.startswith('w'):
                f=power_limit_field(clause)
                if f is None: return self.result([],[],POWER_CONFIGURATION_UNKNOWN if GPU_CONFIGURATION.search(clause) else POWER_CLARIFICATION)
                selected_power.add(f); fields.append(f)
                filters.append((f,op,value*1000 if unit=='kw' else value))
        power_modes={mode for fs,mode in ((BASE_POWER_FIELDS,'base'),(SUPER_POWER_FIELDS,'super')) if fs & selected_power}
        for unit,op,value,clause in limits:
            if unit=='gb':
                if re.search(r'\b(storage|ssd|nvme|emmc)\b',clause): f='Onboard Storage [GB]'
                elif re.search(r'\b(ram|memory)\b',clause) or op!='eq': f=RAM
                else: continue
            elif unit=='tops':
                modes=operating_modes(clause)
                if POWER_WITHOUT_DGPU in selected_power or (SYSTEM_POWER in selected_power and modes):
                    return self.result([],[],'The catalog does not establish that the requested TOPS and system power describe the same operating mode or configuration.')
                if len(modes|power_modes)>1:
                    return self.result([],[],'Specify one operating mode for the paired TOPS and module power limits.')
                f=SUPER if modes|power_modes=={'super'} else TOPS
            elif unit.startswith('v') and re.search(r'\b(input|voltage)\b',clause):
                if op=='eq':
                    filters.extend([('Power Input min (V)','lte',value),('Power Input max (V)','gte',value)])
                    fields+=['Power Input min (V)','Power Input max (V)']; continue
                f='Power Input min (V)' if re.search(r'\b(?:min|minimum|lower)\b',clause) else 'Power Input max (V)'
            elif unit=='tflops':
                return self.result([],[],'This offline filter supports numeric TOPS thresholds. Check the separate FP4 and FP32 values in the catalog.')
            else: continue
            filters.append((f,op,value)); fields.append(f)
        for pat,f in [(r'(\d+)\s*gmsl','GMSL Camera Inputs'),(r'(\d+)\s*poe','PoE Port Count')]:
            m=re.search(pat,l)
            if m: filters.append((f,'gte',int(m[1]))); fields.append(f)
        if fanless:
            mipi = re.search(r'\b(\d+)\s+mipi\b',l)
            if mipi:
                before = LIMIT_CLAUSE.split(l[:mipi.start()])[-1]
                after = LIMIT_CLAUSE.split(l[mipi.end():],maxsplit=1)[0]
                operator = op_from(before,after)
                if operator=='eq' and not re.search(r'\bexactly\s*$',before): operator='gte'
                filters.append(('MIPI Camera Inputs',operator,int(mipi[1])))
                fields.append('MIPI Camera Inputs')
            elif not re.search(r'\b\d+\s+gmsl\b',l) and re.search(r'\b\d+\s+(?:[a-z][\w.-]*\s+){0,2}cameras?\b',l):
                return self.result([],[],'Specify the required camera interface so the offline catalog can verify the camera count.')
        ratings = set(re.findall(r'\bip\s*(\d{2})\b',l))
        if ratings:
            if len(ratings)>1 or re.search(r'\b(?:at least|minimum)\s+ip\s*\d{2}\b',l):
                return self.result([],[],'Please specify the exact required IP rating. The offline catalog does not rank IP ratings.')
            filters.append(('IP Rating','eq','IP'+next(iter(ratings)))); fields.append('IP Rating')
        if re.search(r'\bpoe\b',l) and 'PoE Port Count' not in fields: filters.append(('PoE','eq','Yes')); fields.append('PoE')
        temp=re.search(r'(-?\d+)\s*(?:°\s*c)?\s*(?:to|through)\s*(-?\d+)\s*°?\s*c\b',l)
        if temp:
            minimum, maximum = map(int, temp.groups())
        else:
            temp=re.search(r'(-?\d+)\s*°\s*c\b',l)
            if temp: minimum = maximum = int(temp[1])
        if temp:
            filters.extend([(TMIN,'lte',minimum),(TMAX,'gte',maximum)])
            fields += [TMIN,TMAX,'Operating Temp Condition']
        if re.search(r'\b(memory|ram)\b',l):
            fields += [RAM,'Memory Type']
            if operating_modes(l)=={'base','super'}:
                fields += [MEMORY_BANDWIDTH,SUPER_BANDWIDTH]
        if re.search(r'\b(performance|tops|ai performance)\b',l): fields += [TOPS,SUPER,FP4,'AI Performance Basis']
        if re.search(r'\b(power|watts?)\b|\bbase\b.*\bsuper\b',l) and not temp and not selected_power:
            if names and (lookup_power:=power_limit_field(filter_l)) is not None:
                fields.append(lookup_power)
            elif names and GPU_CONFIGURATION.search(filter_l):
                return self.result([],[],POWER_CONFIGURATION_UNKNOWN)
            elif not re.search(r'\b(?:power supply|input power|power input)\b',l):
                fields += [SYSTEM_POWER] if re.search(r'\b(?:consumption|system power|power draw)\b',l) else [P_MIN,POWER,SP_MIN,SP_MAX]
        if 'railway' in l: fields += RAIL; notes.append('Confirm temperature conditions, camera compatibility, certifications for the target installation and workload performance before design-in.')
        for aliases,f in [(['storage'],'Onboard Storage [GB]'),(['certification'],'Certifications'),(['cooling'],'Cooling'),(['dimensions','size'],'Dimensions'),(['bandwidth'],'Memory Bandwidth (GB/s)'),(['manufacturer'],'Manufacturer'),(['usb'],'USB Ports'),(['ethernet'],'Ethernet Ports'),(['temperature'],TMAX),(['gpu'],'GPU Architecture'),(['cpu'],'CPU Cores')]:
            if any(a in l for a in aliases): fields.append(f)
        if names and re.search(r'\b(?:describe|description|tell me about)\b',l):
            if not fields and not filters and not fanless:
                return self.result(names,['Description'],'Catalog description.')
            fields.append('Description')
        if not filters and not names and not fanless:
            if 'all products' in l or 'list products' in l: return self.result(list(self.by_name),[DEVICE,PLATFORM,RAM,LIFE],'All catalog products.')
            return self.result([],[],'I could not map that question to a supported offline catalog query. Try an exact product name, a comparison, RAM/TOPS/power filter, EOL, or use Catalog Explorer.')
        if not filters and names and not fields:
            return self.result(names,[f for f in self.fields if f!='Product' and any(self.by_name[n].get(f) is not None for n in names)],'Product specification sheet. Unrecognized requests are not inferred.',notes=['See the listed fields and evidence; for an unlisted specification contact Applications Engineering.'])
        # Product lookup requests should not discard the named product for missing categorical facts.
        lookup=bool(names and not filters)
        matched=names if lookup else self.apply(filters,names)
        if selected_power:
            notes.append('Power limit evaluated using: '+', '.join(sorted(selected_power))+'. Unknown values do not qualify.')
        if fanless:
            if vision: fields += ['MIPI Camera Inputs','GMSL Camera Inputs']
            candidates = []
            integration_options = []
            confirmed = 0
            site_limits_unknown = industrial and not temp
            for name in matched:
                product = self.by_name[name]
                cooling = (product.get('Cooling') or '').strip().casefold()
                if system_cooling and product.get(DEVICE) in ('System-on-Module','Developer Kit','Board Kit'):
                    if name in names: notes.append(f'{name} is listed as {product[DEVICE]}. Confirm cooling and environment on the complete system.')
                    elif industrial and vision and product.get(DEVICE)=='System-on-Module':
                        evidence = self.evidence.get((name,'Description'))
                        if evidence and 'industrial-grade' in evidence['Raw evidence'].casefold():
                            integration_options.append(f"Consider {name} only for a custom system design. Validate the carrier, enclosure and cooling ({evidence['PDF']}, p. {evidence['Page']}).")
                    continue
                if cooling not in ('fanless','fan/fanless'):
                    if name in names:
                        notes.append(f'{name}: fanless operation is not established by the catalog.')
                    continue
                qualifiers = []
                if cooling=='fan/fanless': qualifiers.append('confirm the fanless configuration')
                condition = product.get('Operating Temp Condition')
                if condition and (industrial or TMIN in fields): qualifiers.append(condition)
                if industrial:
                    domains = (product.get('Application Domains') or '').casefold()
                    limits = number(product.get(TMIN)) and number(product.get(TMAX))
                    evidence = any(product.get(f) for f in ('IP Rating','Shock Rating','Vibration Rating'))
                    if 'industrial' not in domains and not (limits and evidence):
                        qualifiers.append('industrial operating conditions are not sufficiently documented')
                if qualifiers or site_limits_unknown or vision:
                    details = ''
                    if industrial and number(product.get(RAM)):
                        details = f" ({product[RAM]:g} GB RAM, {product['Cooling']} cooling)"
                    reason = ', '.join(qualifiers) if qualifiers else 'the application requirements still need confirmation'
                    notes.append(f'{name}{details} is conditional: {reason}.')
                else:
                    confirmed += 1
                    notes.append(f'{name} meets the documented cooling and stated catalog filters.')
                if product.get(LIFE)=='EOL': notes.append(f'{name} is listed as end-of-life (EOL). Confirm supply and support before a new deployment.')
                elif not product.get(LIFE): notes.append(f'{name}: lifecycle status is not documented in the supplied catalog.')
                candidates.append(name)
            message = f'{confirmed} confirmed match(es) for the stated catalog requirements.' if confirmed else 'No product in the supplied catalog is fully confirmed to satisfy all the stated requirements.'
            if len(candidates)>confirmed: message += ' Conditional alternatives are listed below.'
            notes.extend(integration_options)
            if candidates and site_limits_unknown:
                notes.append('Confirm the required site temperature range and environmental limits before selecting.')
            if candidates and vision:
                notes.append('Validate the camera interfaces, camera count and inference workload for the vision application.')
            if industrial: notes.append('A standalone module requires a validated carrier, enclosure, power supply and thermal design before complete-system suitability can be assessed.')
            return self.result(candidates,fields+[LIFE],message,notes=notes)
        if filters and not lookup:
            notes.insert(0,'Applied: '+'; '.join(f'{f} {op} {v:g}' if number(v) else f'{f} {op} {v}' for f,op,v in filters)+'. Unknown values do not qualify.')
        if POWER in selected_power: fields += [SP_MAX,TOPS]; notes.append('A base-mode power match does not imply a Super-mode match.')
        if TMAX in fields: notes.append('Device operating temperature is not module junction or TTP temperature; check the listed operating conditions.')
        if not matched: return self.result([],[],'No catalog products satisfy all recognized constraints. Missing values were excluded.',notes=notes)
        message = f'{len(matched)} product{"s" if len(matched)!=1 else ""} '+('matched the documented constraints.' if filters and not lookup else 'with listed specifications.')
        if lookup and len(matched)==1:
            message = self.specification_answer(matched[0],fields) or message
        if len(filters)==4 and (DEVICE,'eq','System-on-Module') in filters and (PLATFORM,'eq','NVIDIA Jetson') in filters:
            minimums = {field:value for field,op,value in filters if op=='gte'}
            if RAM in minimums and TOPS in minimums:
                module_count = sum(product.get(DEVICE)=='System-on-Module' and product.get(PLATFORM)=='NVIDIA Jetson'
                                   for product in self.products)
                message = f'{len(matched)} of {module_count} Jetson modules meet both requirements: at least {minimums[RAM]:g} GB RAM and at least {minimums[TOPS]:g} listed TOPS.'
                notes.append('All matches qualify on their standard TOPS. FP4 TFLOPS are listed separately and were excluded from the filter.')
        return self.result(matched,list(dict.fromkeys(fields+[LIFE])),message,notes=notes)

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
