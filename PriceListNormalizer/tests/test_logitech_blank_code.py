import sys
import unittest
from pathlib import Path
from io import BytesIO
from datetime import date
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from providers.intcomex import leer


class LogitechBlankCodeTests(unittest.TestCase):
    def test_blank_code_header_not_volume_or_pvp(self):
        f=BytesIO()
        pd.DataFrame([
            ['Mouse','ID010LOG58','910-004053','Mouse M90',12,3.5,5390,3.38],
            ['Mouse','ID010LOG59','910-001601','Sin stock',0,5.7,8690,5.46],
            ['Mouse','100017222','910-002000','Código numérico',2,8,12000,7],
        ],columns=['Categoría',' ','Logitech Part Number','DESCRIPCIÓN','STOCK','COSTO NETO USD','PVP SUGERIDO','COSTO NETO USD VOLUMEN']).to_excel(f,index=False)
        f.name='Logitech.xlsx'
        d,_,_=leer(f,date(2026,12,23),'USD')
        self.assertEqual(d.provider_code.tolist(),['ID010LOG58','100017222'])
        self.assertEqual(d.currency_unaware_cost_neto.tolist(),[3.5,8])
        self.assertEqual(d.mpn.tolist(),['910-004053','910-002000'])

