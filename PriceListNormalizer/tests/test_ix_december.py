import sys
import unittest
from io import BytesIO
from pathlib import Path
from datetime import date
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from providers.intcomex import leer


class DecemberTests(unittest.TestCase):
    def test_tplink_promo_ignores_clp(self):
        f = BytesIO()
        pd.DataFrame([['TP-Link', 'IX1', 'PN1', 'Switch', 15, 177.8, 158.982, 166931.1]], columns=[
            'Manuf Brand', 'Product ID', 'MPN', 'Product Name Trax', 'Stock', 'Precio regular', 'precio promo USD', 'valor CLP']).to_excel(f,index=False)
        f.name = 'TP.xlsx'
        d, _, _ = leer(f,date(2026,12,23),'USD')
        self.assertEqual(d.currency_unaware_cost_neto.tolist(),[158.982])
        self.assertEqual(d.brand.tolist(),['TP-Link'])
        self.assertEqual(d['name'].tolist(),['Switch'])

    def test_hp_no_transit_and_other_sheets(self):
        f = BytesIO()
        with pd.ExcelWriter(f,engine='openpyxl') as w:
            pd.DataFrame([['IX1','PN1','3103fdw',4,'USD 277,17',10],['IX2','PN2','3003dw',0,'USD 175,78',10]],columns=[
                'SKU','MPN','Modelo','Stock','Precio neto','TRANSITO']).to_excel(w,sheet_name='Inventario',index=False)
            pd.DataFrame([['PN3',900]],columns=['PN','Valor']).to_excel(w,sheet_name='Precios',index=False)
        f.name='HP.xlsx'
        d, _, _ = leer(f,date(2026,12,23),'USD')
        self.assertEqual(d.provider_code.tolist(),['IX1'])
        self.assertEqual(d.quantity.tolist(),[4])
        self.assertEqual(d.currency_unaware_cost_neto.tolist(),[277.17])
        self.assertEqual(d['name'].tolist(),['3103fdw'])

