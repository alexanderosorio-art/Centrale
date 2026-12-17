import sys
import unittest
from io import BytesIO
from pathlib import Path
from datetime import date
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from providers.ingram import leer


class EpsonTests(unittest.TestCase):
    def test_available_stock_and_explicit_clp(self):
        f=BytesIO()
        pd.DataFrame([[4442631,'SCT3170SR','EPSON CHILE S.A.','Plotter',1,7,'CLP','609,157.21']],columns=[
            'SKU','Part Number','Marca','Descripción','Cantidad','Inventario Disponible','Moneda','Precio Unitario']).to_excel(f,index=False)
        f.name='Epson.xlsx'
        d,_,_=leer(f,date(2026,12,31),'USD')
        self.assertEqual(d.provider_code.tolist(),['4442631'])
        self.assertEqual(d.quantity.tolist(),[7])
        self.assertEqual(d.currency_unaware_cost_neto.tolist(),[609157.21])
        self.assertEqual(d.currency.tolist(),['CLP'])
        self.assertEqual(d.attrs['currency_policy'],'SOURCE')

