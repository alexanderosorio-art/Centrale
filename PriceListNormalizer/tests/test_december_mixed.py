import sys
import unittest
from io import BytesIO
from pathlib import Path
from datetime import date
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from processing import procesar_archivos
from file_readers import sugerir_hojas


class MixedDecemberTests(unittest.TestCase):
    def test_black_unit_offer_and_nexsys_value(self):
        f=BytesIO()
        with pd.ExcelWriter(f,engine='openpyxl') as w:
            pd.DataFrame([['5862258','PN1','SSD',1226,722,34.27,32,31,'22.12.2026']],columns=[
                'SKU IM','Modelo','Material Description','Inv Total','Inv Libre','Precio Normal USD','Oferta BLACK Desde 1 unid.','Super BLACK Desde 5 unid.','Vigenvia']).to_excel(w,sheet_name='Ingram',index=False)
            pd.DataFrame([['PN2','Memoria',50,100,65]],columns=['SKU','Descripción','Stock','Transito','Valor UNT USD']).to_excel(w,sheet_name='Nexsys',index=False)
        f.name='Diciembre.xlsx'
        for proveedor,precio,stock in [('Ingram',32,722),('Nexsys',65,50)]:
            self.assertEqual(sugerir_hojas(['Nexsys','Ingram'],proveedor),[proveedor])
            f.seek(0)
            _,d=procesar_archivos([f],date(2026,12,31),proveedor,hojas_por_archivo={0:[proveedor]})
            self.assertEqual(d.currency_unaware_cost_neto.tolist(),[precio])
            self.assertEqual(d.quantity.tolist(),[stock])
            if proveedor=='Ingram':
                self.assertEqual(d.expiry_date.tolist(),['22-12-2026  12:00'])
            else:
                self.assertEqual(d.mpn.tolist(),['PN2'])

