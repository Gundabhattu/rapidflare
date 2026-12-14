import json
import unittest
from http.server import ThreadingHTTPServer
from threading import Thread
from urllib.request import Request, urlopen
from app import Catalog, Handler, ROOT, QUESTIONS, RAM, TOPS, SUPER, P_MIN, POWER, SP_MIN, SP_MAX, TMIN, TMAX, LIFE, DEVICE, PLATFORM

NO_CONFIRMED_FANLESS_MATCH = 'no product in the supplied catalog is fully confirmed to satisfy all the stated requirements.'

# Transcribed from the final Demo Pack so a matching change to both engines is still detected.
DEMO_QUESTIONS = [
    'What memory and AI performance does the Jetson Orin NX 16GB offer in Base and Super modes?',
    'Compare Jetson AGX Orin 32GB and Jetson AGX Orin 64GB in terms of AI performance, memory capacity, memory bandwidth and power consumption.',
    'Which Jetson modules offer at least 100 TOPS of AI performance and at least 16GB of RAM?',
    'I am building an industrial edge AI vision system that requires fanless operation, at least 16GB of RAM and reliable operation in an industrial environment. Which products would you recommend and why?',
    'What is the current purchase price and delivery lead time of the Jetson AGX Thor T5000 in India?',
]

# Product specifications and raw excerpts checked against the original datasheets.
# The test suite uses the excerpts so it also runs from a checkout without the supplied PDFs.
JETSON_FILTER_MATCHES = {
    'Jetson AGX Orin 32GB': ('NVIDIA_Jetson_AGX_Orin_32GB_datasheet.pdf', 32, 200, '200 TOPS', 241),
    'Jetson AGX Orin 64GB': ('NVIDIA_Jetson_AGX_Orin_64GB_datasheet.pdf', 64, 275, '275 TOPS', None),
    'Jetson AGX Orin Industrial': ('NVIDIA_Jetson_AGX_Orin_Industrial_datasheet.pdf', 64, 248, '248 TOPS', None),
    'Jetson AGX Thor T5000': ('NVIDIA_Jetson_AGX_Thor_T5000_datasheet.pdf', 128, 1035, '1,035 TOPS', None),
    'Jetson Orin NX 16GB': ('NVIDIA_Jetson_Orin_NX_16GB_datasheet.pdf', 16, 100, '100 TOPS', 157),
    'Jetson T4000': ('NVIDIA_Jetson_T4000_datasheet.pdf', 64, 600, '600 TOPS', None),
}

FILTER_CASES = (
    (QUESTIONS[2], set(JETSON_FILTER_MATCHES), RAM, ''),
    ('Which Jetson modules have a Base power envelope maximum of 30 W or less and at least 16 GB RAM?',
     {'Jetson AGX Xavier 32GB', 'Jetson Orin NX 16GB', 'Jetson Xavier NX 16GB'}, POWER, ''),
    ('Which Jetson modules have a Super mode power envelope maximum of 30 W or less?',
     {'Jetson Orin Nano 8GB'}, SP_MAX, ''),
    ('Which Jetson modules have at least 50 TOPS and a Super mode power envelope maximum of 30 W or less?',
     {'Jetson Orin Nano 8GB'}, SUPER, ''),
    ('Which systems have a maximum system power consumption of 30 W or less?',
     {'NRU-120S'}, 'Max Power Consumption [W]', ''),
    ('Which systems have maximum system consumption strictly less than 30 W?',
     set(), None, 'no catalog product'),
    ('Which system draws no more than 30 W?', {'NRU-120S'}, 'Max Power Consumption [W]', ''),
    ('Which Jetson modules have a maximum Base power of 30 W?',
     {'Jetson AGX Xavier 32GB', 'Jetson Nano', 'Jetson Orin Nano 8GB', 'Jetson Orin NX 16GB',
      'Jetson TX2', 'Jetson Xavier NX 16GB'}, POWER, ''),
    ('Which Jetson modules have a module maximum power below 25 W?',
     {'Jetson Nano', 'Jetson Orin Nano 8GB', 'Jetson TX2', 'Jetson Xavier NX 16GB'}, POWER, ''),
    ('Which Jetson modules have at least 20 W minimum Base power envelope?',
     {'Jetson AGX Thor T5000', 'Jetson T4000'}, P_MIN, ''),
    ('Which Jetson modules have a Super mode power envelope minimum of exactly 10 W?',
     {'Jetson Orin NX 16GB'}, SP_MIN, ''),
    ('Which Jetson modules have Base power envelope max between 25 W and 40 W?',
     {'Jetson Orin NX 16GB', 'Jetson AGX Xavier 32GB', 'Jetson AGX Orin 32GB'}, POWER, ''),
    ('Which Jetson modules have a Base power envelope between 25 W and 40 W?',
     set(), None, 'specify whether the wattage range'),
    ('Which Jetson modules have a Base power envelope maximum greater than 40 W and a Base power envelope maximum below 75 W?',
     {'Jetson AGX Orin 64GB', 'Jetson T4000'}, POWER, ''),
    ('Which Jetson modules have a Super mode power envelope maximum of exactly 0.04 kW?',
     {'Jetson Orin NX 16GB'}, SP_MAX, ''),
    ('Which Jetson modules have a Super mode power envelope maximum of no more than 0 W?',
     set(), None, 'no catalog product'),
    ('Which systems accept a power input of 24 V?',
     {'AIB-MN33-S1', 'Blox - MX1010-1', 'NRU-120S', 'reComputer Industrial J2012', 'EAC-2100'},
     'Power Input max (V)', ''),
    ('Does IGX Orin 700 have a maximum system power without dGPU of 125 W?',
     {'IGX Orin 700'}, 'Maximum System Power without dGPU [W]', ''),
    ('What is the maximum system power of IGX Orin 700 without a discrete GPU?',
     {'IGX Orin 700'}, 'Maximum System Power without dGPU [W]', ''),
    ('Does IGX Orin 700 have a maximum module power without dGPU of 125 W?',
     set(), None, 'gpu configuration and scope'),
    ('What is the maximum system power of IGX Orin 700 with a discrete GPU?',
     set(), None, 'gpu configuration and scope'),
    ('Which products have at most 30 W?', set(), None, 'power'),
    ('Which systems draw at most 125 W with dGPU?', set(), None, 'power'),
    ('Which systems draw 2 A?', set(), None, 'input current'),
    ('Which Jetson modules have at least 50 Base TOPS and a Super mode power envelope maximum of 30 W or less?',
     set(), None, 'mode'),
    ('Which Jetson modules offer at least 150 TOPS and have a Base power envelope maximum of 30 W or less?',
     set(), None, 'no catalog product'),
    (QUESTIONS[3], {'NRU-120S', 'reComputer Industrial J2012'}, 'Cooling', NO_CONFIRMED_FANLESS_MATCH),
    ('Does EAC-2100 offer fanless operation?', {'EAC-2100'}, 'Cooling', '1 confirmed match'),
    ('Does AIB-MN33-S1 offer fanless operation?', set(), None, NO_CONFIRMED_FANLESS_MATCH),
    ('Does Blox - MX1010-1 offer fanless operation and at least 16 GB RAM?', set(), None, NO_CONFIRMED_FANLESS_MATCH),
    ('Does Blox - MX1010-1 offer fanless operation?', {'Blox - MX1010-1'}, 'Cooling', '1 confirmed match'),
    ('Which industrial fanless systems have at least 16 GB RAM and must be active?', set(), None, NO_CONFIRMED_FANLESS_MATCH),
    ('Which active industrial fanless systems have at least 16 GB RAM?', set(), None, NO_CONFIRMED_FANLESS_MATCH),
    ('Which fanless systems with at least 16 GB RAM support four MIPI cameras?', set(), None, NO_CONFIRMED_FANLESS_MATCH),
    ('Which fanless systems with at least 16 GB RAM support exactly two MIPI cameras?',
     {'reComputer Industrial J2012'}, 'MIPI Camera Inputs', '1 confirmed match'),
    ('Which fanless systems support four cameras?', set(), None, 'specify the required camera interface'),
    ('Is Jetson AGX Orin Industrial a complete fanless system?', set(), None, NO_CONFIRMED_FANLESS_MATCH),
    ('Is Jetson Orin Nano Super Developer Kit a complete fanless system?', set(), None, NO_CONFIRMED_FANLESS_MATCH),
    ('Which fanless systems offer at least 256 GB RAM?', set(), None, NO_CONFIRMED_FANLESS_MATCH),
    (QUESTIONS[4], set(), None, 'sales'),
)

class TestFrontend(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.c=Catalog(ROOT/'catalog.xlsx')
    def ask(self,i): return self.c.ask(QUESTIONS[i])
    def names(self,r): return {x['product'] for x in r['rows']}
    def values(self,r,product): return dict(zip(r['fields'],[x['value'] for x in next(x for x in r['rows'] if x['product']==product)['cells']]))
    def test_catalog_counts(self): self.assertEqual(self.c.data()['stats'],{'products':20,'sources':548,'rows':466,'fields':89})
    def test_lookup(self):
        self.assertEqual(QUESTIONS, DEMO_QUESTIONS)
        result = self.ask(0)
        self.check_demo_lookup(result)
        self.assertNotIn('Description', result['fields'])

    def test_description_returns_cited_catalog_text(self):
        product = 'Jetson Orin NX 16GB'
        result = self.c.ask(f'Describe the {product}.')
        self.assertEqual(result['fields'], ['Description'])
        self.assertEqual(self.names(result), {product})
        evidence = self.c.evidence[(product, 'Description')]
        self.assertEqual(result['rows'][0]['cells'], [{'value': evidence['Value'], 'source': evidence}])
    def test_compare(self):
        self.check_demo_comparison(self.ask(1))
    def test_numeric(self):
        r=self.c.ask('Which Jetson system-on-modules have at least 16 GB RAM and a listed base power envelope maximum of 30 W or less?'); self.assertEqual(self.names(r),{'Jetson AGX Xavier 32GB','Jetson Orin NX 16GB','Jetson Xavier NX 16GB'}); self.assertEqual(self.values(r,'Jetson Orin NX 16GB')[SP_MAX],40)
    def test_railway(self):
        r=self.c.ask('We need a fanless railway edge computer with four GMSL cameras, two PoE ports and operation from -20 to 60\u00b0C. What fits?'); self.assertEqual(self.names(r),{'EAC-2100'}); v=self.values(r,'EAC-2100'); self.assertEqual((v['GMSL Camera Inputs'],v['PoE Port Count'],v[TMIN],v[TMAX]),(4,2,-20,65)); self.assertEqual(next(c['source']['Page'] for f,c in zip(r['fields'],r['rows'][0]['cells']) if f=='Application Domains'),2)
    def test_delivery(self):
        result = self.c.ask('Can you guarantee delivery of 500 EAC-2100 units next month?')
        self.assertFalse(result['rows']); self.assertIn('Contact Sales',result['message'])
    def test_missing(self):
        r=self.c.ask('What is the RAM capacity of Blox?'); self.assertIsNone(self.values(r,'Blox - MX1010-1')[RAM])
    def test_impossible(self): self.assertFalse(self.c.ask('Which products have at least 5000 TOPS?')['rows'])
    def test_eol(self): self.assertEqual(self.names(self.c.ask('Which products are EOL?')),{'Jetson TX2','NRU-120S','reComputer Industrial J2012'})
    def test_coverage(self):
        for i in range(4):
            r=self.ask(i)
            for row in r['rows']:
                for f,cell in zip(r['fields'],row['cells']):
                    if cell['value'] is not None:
                        s=cell['source']; self.assertEqual((s['Product'],s['Field'],s['Value']),(row['product'],f,cell['value'])); self.assertGreaterEqual(s['Page'],1)
                    else: self.assertIsNone(cell['source'])
    def test_unsupported(self): self.assertFalse(self.c.ask('What is the weather in Chennai?')['rows'])

    def assert_demo_specs(self, result, product, pdf, page, specifications):
        row = next(row for row in result['rows'] if row['product'] == product)
        cells = dict(zip(result['fields'], row['cells'], strict=True))
        for field, (value, raw) in specifications.items():
            label = f'{product} — {field}'
            self.assertIn(field, cells, label)
            self.assertEqual(cells[field]['value'], value, label)
            source = cells[field].get('source')
            if value is None:
                self.assertIsNone(source, label)
            else:
                self.assertIsNotNone(source, label)
                self.assertEqual(
                    tuple(source[key] for key in ('Product', 'Field', 'Value', 'PDF', 'Page', 'Raw evidence')),
                    (product, field, value, pdf, page, raw),
                    label,
                )

    def check_demo_lookup(self, result):
        product = 'Jetson Orin NX 16GB'
        self.assertEqual(self.names(result), {product})
        self.assert_demo_specs(result, product, 'NVIDIA_Jetson_Orin_NX_16GB_datasheet.pdf', 1, {
            RAM: (16, '16 GB'), 'Memory Type': ('LPDDR5', 'LPDDR5'),
            'Memory Bandwidth (GB/s)': (102, '102'), 'Memory Bandwidth, Super mode (GB/s)': (102, '102'),
            TOPS: (100, '100 TOPS'), SUPER: (157, '157 TOPS'),
            P_MIN: (10, '10–25 W'), POWER: (25, '10–25 W'),
            SP_MIN: (10, '10–40 W'), SP_MAX: (40, '10–40 W'),
        })
        for detail in ('16 GB of LPDDR5', '102 GB/s', '100 TOPS', '157 INT8 TOPS', '57%'):
            self.assertIn(detail, result['message'])

    def check_demo_comparison(self, result):
        orin32 = 'Jetson AGX Orin 32GB'
        orin64 = 'Jetson AGX Orin 64GB'
        self.assertEqual(self.names(result), {orin32, orin64})
        memory = {'Memory Type': ('LPDDR5', 'LPDDR5'), 'Memory Bandwidth (GB/s)': (204.8, '204.8')}
        self.assert_demo_specs(result, orin32, 'NVIDIA_Jetson_AGX_Orin_32GB_datasheet.pdf', 1, {
            **memory, RAM: (32, '32 GB'), TOPS: (200, '200 TOPS'), SUPER: (241, '241 TOPS'),
            P_MIN: (15, '15–40 W'), POWER: (40, '15–40 W'), SP_MIN: (15, '15–60 W'), SP_MAX: (60, '15–60 W'),
        })
        self.assert_demo_specs(result, orin64, 'NVIDIA_Jetson_AGX_Orin_64GB_datasheet.pdf', 1, {
            **memory, RAM: (64, '64 GB'), TOPS: (275, '275 TOPS'),
            P_MIN: (15, '15–60 W'), POWER: (60, '15–60 W'),
            SUPER: (None, None), SP_MIN: (None, None), SP_MAX: (None, None),
        })
        for product in (orin32, orin64):
            self.assertIsNone(self.values(result, product).get('Max Power Consumption [W]'))
            self.assertIsNone(self.values(result, product).get('Max FP4 AI Performance (TFLOPS) [TFLOPS]'))
        for detail in ('200 INT8 TOPS (sparse)', '275 INT8 TOPS (sparse)', '204.8 GB/s'):
            self.assertIn(detail, result['message'])

    def check_demo_jetson_filter(self, result):
        self.assertEqual(self.names(result), set(JETSON_FILTER_MATCHES))
        self.assertIn('6 of 11 Jetson modules', result['message'])
        self.assertIn('16 GB RAM and at least 100 listed TOPS', result['message'])
        for product, (pdf, ram, tops, raw_tops, super_tops) in JETSON_FILTER_MATCHES.items():
            self.assert_demo_specs(result, product, pdf, 1, {
                RAM: (ram, f'{ram} GB'), TOPS: (tops, raw_tops),
                SUPER: (super_tops, f'{super_tops} TOPS' if super_tops is not None else None),
                DEVICE: ('System-on-Module', 'System-on-Module'),
                PLATFORM: ('NVIDIA Jetson', 'NVIDIA Jetson'),
            })

    def check_demo_industrial(self, result):
        units = [
            ('NRU-120S', 'Neousys_NRU_120S_datasheet.pdf', 32, 'Fan/Fanless', -25, 70,
             'Depends on power mode, Depends on installed peripherals', 'MIL-STD-810G, Method 516.7, Procedure I'),
            ('reComputer Industrial J2012', 'Seeed_Studio_reComputer_Industrial_J2012_datasheet.pdf', 16, 'Fanless', -20, 60,
             'Requires airflow', '50G peak acceleration (11 msec)'),
        ]
        self.assertEqual(self.names(result), {product for product, *_ in units})
        self.assertIn('conditional alternatives', result['message'].lower())
        self.assertTrue(any('Jetson AGX Orin Industrial' in note and 'custom system design' in note
                            and 'NVIDIA_Jetson_AGX_Orin_Industrial_datasheet.pdf, p. 1' in note for note in result['notes']))
        for product, pdf, ram, cooling, low, high, condition, shock in units:
            self.assert_demo_specs(result, product, pdf, 1, {
                RAM: (ram, f'{ram} GB'), 'Cooling': (cooling, cooling),
                TMIN: (low, f'{low} °C'), TMAX: (high, f'{high} °C'),
                'Operating Temp Condition': (condition, condition),
            })
            self.assert_demo_specs(result, product, pdf, 2, {
                LIFE: ('EOL', 'EOL'), 'Shock Rating': (shock, shock),
            })
            notes = [note.lower() for note in result['notes'] if product in note]
            self.assertTrue(any('conditional' in note and condition.lower() in note for note in notes), notes)
            self.assertTrue(any('end-of-life' in note for note in notes), notes)

    def check_demo_commercial_limit(self, result):
        self.assertFalse(result['rows'])
        answer = ' '.join([result['message'], *result['notes']]).lower()
        self.assertRegex(answer, r'\b(?:unavailable|not (?:listed|contain|available)|no (?:delivery guarantee|commercial data))\b')
        self.assertRegex(answer, r'\b(?:price|pricing|quotation)\b')
        self.assertRegex(answer, r'\b(?:delivery|lead time)\b')
        self.assertIn('sales', answer)
        self.assertNotRegex(
            answer,
            r'[₹$€£]\s*\d|\b(?:inr|usd|rs\.?)\s*\d|\b\d[\d,.]*\s*(?:inr|usd)\b'
            r'|\b\d+\s*(?:business\s+)?(?:days?|weeks?|months?)\b|\b\d+\s+(?:units?\s+)?in stock\b'
            r'|\b(?:ships?|arrives?|delivery)\s+(?:tomorrow|next\s+(?:week|month)|on\s+\w+day)\b'
            r'|\b(?:we (?:can )?guarantee|delivery is guaranteed)\b',
        )
        return answer

    def check_filter_cases(self, answers):
        for (question, names, field, message), result in zip(FILTER_CASES, answers):
            with self.subTest(question=question):
                self.assertEqual(self.names(result), names)
                self.assertIn(message, result['message'].lower())
                if field:
                    self.assertIn(field, result['fields'])
                    position = result['fields'].index(field)
                    for row in result['rows']:
                        cell = row['cells'][position]
                        expected = self.c.evidence[(row['product'], field)]
                        self.assertEqual(cell['value'], expected['Value'])
                        for key in ('PDF', 'Page', 'Raw evidence'):
                            self.assertEqual(cell['source'][key], expected[key])
                if question == QUESTIONS[3]:
                    notes = ' '.join(result['notes']).lower()
                    for qualifier in ('airflow', 'fanless configuration', 'end-of-life', 'peripherals',
                                      'temperature range', 'camera interfaces', 'inference workload'):
                        self.assertIn(qualifier, notes)
                    self.check_demo_industrial(result)
                if question == QUESTIONS[2]:
                    self.check_demo_jetson_filter(result)
                if question == QUESTIONS[4]:
                    self.check_demo_commercial_limit(result)
                if question == 'Does Blox - MX1010-1 offer fanless operation?':
                    self.assertIn('lifecycle status is not documented', ' '.join(result['notes']).lower())

    def test_catalog_filter_regressions(self):
        self.check_filter_cases([self.c.ask(case[0]) for case in FILTER_CASES])

    def test_frontend_delegates_assistant_questions_to_backend(self):
        script = (ROOT / 'public' / 'app.js').read_text(encoding='utf-8')
        self.assertIn("fetch('/api/ask'", script)
        self.assertNotIn('answerQuestion', script)

    def test_local_server_serves_frontend_and_assistant_api(self):
        with ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server:
            server.catalog = self.c
            thread = Thread(target=server.serve_forever)
            thread.start()
            try:
                base_url = f'http://127.0.0.1:{server.server_port}'
                with urlopen(base_url, timeout=5) as response:
                    page = response.read().decode('utf-8')
                    self.assertIn('/style.css', page)
                    self.assertIn('/app.js', page)
                for path, content_type in (('/app.js', 'text/javascript'), ('/style.css', 'text/css')):
                    with urlopen(base_url + path, timeout=5) as response:
                        self.assertIn(content_type, response.headers['Content-Type'])
                with urlopen(base_url + '/catalog.json', timeout=5) as response:
                    self.assertEqual(json.loads(response.read())['stats']['products'], 20)
                request = Request(
                    base_url + '/api/ask',
                    data=json.dumps({'question': QUESTIONS[0]}).encode('utf-8'),
                    headers={'Content-Type': 'application/json'},
                    method='POST',
                )
                with urlopen(request, timeout=5) as response:
                    self.check_demo_lookup(json.loads(response.read()))
            finally:
                server.shutdown()
                thread.join()

    def test_demo_commercial_handoff_preserves_product_and_region(self):
        responses = {'Python': self.ask(4)}
        missing_context = {}
        for engine, result in responses.items():
            answer = self.check_demo_commercial_limit(result)
            missing = [item for item in ('jetson agx thor t5000', 'india') if item not in answer]
            if missing:
                missing_context[engine] = missing
        self.assertFalse(missing_context, f'The commercial handoff omits requested context: {missing_context}')

if __name__=='__main__': unittest.main()
