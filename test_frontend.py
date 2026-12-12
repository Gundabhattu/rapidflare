import unittest
from app import Catalog, ROOT, QUESTIONS, RAM, TOPS, SUPER, POWER, SP_MAX, TMIN, TMAX, LIFE
class TestFrontend(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.c=Catalog(ROOT/'catalog.xlsx')
    def ask(self,i): return self.c.ask(QUESTIONS[i])
    def names(self,r): return {x['product'] for x in r['rows']}
    def values(self,r,product): return dict(zip(r['fields'],[x['value'] for x in next(x for x in r['rows'] if x['product']==product)['cells']]))
    def test_catalog_counts(self): self.assertEqual(self.c.data()['stats'],{'products':20,'sources':548,'rows':466,'fields':89})
    def test_lookup(self):
        r=self.ask(0); v=self.values(r,'Jetson Orin NX 16GB'); self.assertEqual((v[RAM],v[TOPS],v[SUPER],v[POWER],v[SP_MAX]),(16,100,157,25,40))
    def test_compare(self):
        r=self.ask(1); self.assertEqual(self.names(r),{'Jetson AGX Orin 32GB','Jetson AGX Orin 64GB'}); self.assertEqual(self.values(r,'Jetson AGX Orin 64GB')[TOPS],275); self.assertIsNone(self.values(r,'Jetson AGX Orin 64GB')[SUPER])
    def test_numeric(self):
        r=self.ask(2); self.assertEqual(self.names(r),{'Jetson AGX Xavier 32GB','Jetson Orin NX 16GB','Jetson Xavier NX 16GB'}); self.assertEqual(self.values(r,'Jetson Orin NX 16GB')[SP_MAX],40)
    def test_railway(self):
        r=self.ask(3); self.assertEqual(self.names(r),{'EAC-2100'}); v=self.values(r,'EAC-2100'); self.assertEqual((v['GMSL Camera Inputs'],v['PoE Port Count'],v[TMIN],v[TMAX]),(4,2,-20,65)); self.assertEqual(next(c['source']['Page'] for f,c in zip(r['fields'],r['rows'][0]['cells']) if f=='Application Domains'),2)
    def test_delivery(self): self.assertFalse(self.ask(4)['rows']); self.assertIn('Contact Sales',self.ask(4)['message'])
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
if __name__=='__main__': unittest.main()
