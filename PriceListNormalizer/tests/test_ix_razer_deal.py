import sys
import unittest
from io import BytesIO
from pathlib import Path
from datetime import date
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from providers.intcomex import leer


class RazerDealTests(unittest.TestCase):
    def test_normal_price_not_volume_deal(self):
        f=BytesIO()
        pd.DataFrame([
            ['RZ04-03240100-R3U1','MM000RZR73','Audio','Razer BlackShark',847,35.7696,33,30],
            ['PN2','IX2','Audio','Sin stock',0,85,75,20],
        ],columns=['MPN','SKU INTCOMEX','Categoria','Descripción','STOCK ACTUAL','COSTO NORMAL','Costo Deal','Unidades a comprar']).to_excel(f,index=False)
        f.name='Razer.xlsx'
        d,_,_=leer(f,date(2026,12,30),'USD')
        self.assertEqual(d.provider_code.tolist(),['MM000RZR73'])
        self.assertEqual(d.currency_unaware_cost_neto.tolist(),[35.7696])
        self.assertEqual(d.quantity.tolist(),[847])
        self.assertEqual(d.mpn.tolist(),['RZ04-03240100-R3U1'])
        self.assertTrue(d.brand.eq('').all())

