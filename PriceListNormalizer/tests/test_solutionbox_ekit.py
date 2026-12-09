import sys
import unittest
from io import BytesIO
from pathlib import Path
from datetime import date
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from providers.solutionbox import leer


class EkitTests(unittest.TestCase):
    def test_monthly_promotion_and_duplicate_pn_preserved(self):
        f = BytesIO()
        pd.DataFrame([
            ['02355VFB', 'AP761', 'Outdoor AP', 201.65, 8],
            ['98012947', 'S310-24U4X', 'Switch', 593.88, 4],
            ['02314APV', 'PAC600', 'Módulo', None, None],
            ['98012947', 'S310-24U4X (+ Power Módule 1000W)', 'Switch', 624.88, 1],
        ], columns=['PN ', 'Modelo', 'Descripción Ampliada', 'PROMOCION DICIEMBRE 2026', 'Stock']).to_excel(f,index=False)
        f.name='eKit.xlsx'
        d, _, _ = leer(f,date(2026,12,23),'USD')
        self.assertEqual(d.provider_code.tolist(),['02355VFB','98012947','98012947'])
        self.assertEqual(d.currency_unaware_cost_neto.tolist(),[201.65,593.88,624.88])
        self.assertEqual(d.quantity.tolist(),[8,4,1])
        self.assertEqual(d.mpn.tolist(),d.provider_code.tolist())
        self.assertTrue(d.brand.eq('').all())

