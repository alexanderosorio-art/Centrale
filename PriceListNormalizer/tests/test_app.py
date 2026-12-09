"""Smoke test de Streamlit con cargas sintéticas, sin navegador ni credenciales."""
import sys
import unittest
from unittest.mock import patch
from pathlib import Path
from streamlit.testing.v1 import AppTest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_providers import excel, PLANTILLAS


class AppTests(unittest.TestCase):
    def setUp(self):
        # Las pruebas sintéticas no deben incrementar estadísticas reales.
        self.addCleanup(patch.stopall)
        patch('usage_history.disponible', return_value=False).start()

    def test_stock_mode_name(self):
        source = Path(__file__).resolve().parents[1] / 'app.py'
        app = AppTest.from_file(str(source), default_timeout=20).run()
        app.radio(key='pagina').set_value('Bases de códigos').run()
        self.assertFalse(app.exception)
        self.assertEqual(app.file_uploader[0].key, 'base_archivo')

    def test_contextual_help_and_short_interface(self):
        source = Path(__file__).resolve().parents[1] / 'app.py'
        app = AppTest.from_file(str(source), default_timeout=20).run()
        self.assertFalse(app.exception)
        self.assertIn('PDF', app.file_uploader[0].proto.help)
        self.assertFalse(any('Puedes seleccionar varios archivos.' in c.value for c in app.caption))
        app.selectbox(key='proveedor_lista').select('Facciatech').run()
        self.assertIn('Precio Neto detalle', app.selectbox(key='proveedor_lista').proto.help)
        self.assertEqual(app.button(key='procesar_listas').proto.type, 'primary')

    def test_paste_list_section_is_not_rendered(self):
        source = Path(__file__).resolve().parents[1] / 'app.py'
        app = AppTest.from_file(str(source), default_timeout=20).run()
        self.assertFalse(app.exception)
        self.assertFalse(app.text_area)
        self.assertFalse(any(expander.label == 'Lista' for expander in app.expander))

    def test_upload_process_and_reset(self):
        source = Path(__file__).resolve().parents[1] / 'app.py'
        wrapper = f'''import streamlit as st
from unittest.mock import patch
from pathlib import Path
with patch('streamlit.file_uploader', return_value=st.session_state.get('_files', [])):
    exec(compile(Path({str(source)!r}).read_text(encoding='utf-8'), {str(source)!r}, 'exec'))
'''
        app = AppTest.from_string(wrapper, default_timeout=20).run()
        self.assertFalse(app.exception)
        app.session_state['_files'] = [excel(PLANTILLAS['Intcomex'], [['A', 12.75, 3]], name='Intcomex.xlsx')]
        app.run()
        self.assertEqual(app.selectbox(key='proveedor_lista').value, 'Intcomex')
        self.assertEqual(app.selectbox(key='moneda_lista_Intcomex').value, 'USD')
        app.button(key='procesar_listas').click().run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.session_state['lote'][1]), 1)
        app.selectbox(key='moneda_lista_Intcomex').select('CLP').run()
        self.assertNotIn('lote', app.session_state)
        app.button(key='procesar_listas').click().run()
        self.assertEqual(app.session_state['lote'][1].iloc[0].currency, 'CLP')
        app.session_state['_files'] = [excel(PLANTILLAS['Ingram'], [['A', 12, 3]], name='Ingram.xlsx', second_sheet=True)]
        app.run()
        self.assertEqual(app.selectbox(key='proveedor_lista').value, 'Ingram')
        self.assertNotIn('lote', app.session_state)
        # El adaptador de pruebas conserva el valor vacío al cambiar de archivo;
        # en la interfaz las hojas nuevas parten seleccionadas para quitarlas con ×.
        app.multiselect[0].select('MATERIAL').select('OTRA').run()
        app.button(key='procesar_listas').click().run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.session_state['lote'][1]), 2)

    def test_clear_uploaded_lists_and_result_preserves_bases(self):
        source = Path(__file__).resolve().parents[1] / 'app.py'
        wrapper = f'''import streamlit as st
from unittest.mock import patch
from pathlib import Path
def uploaded(*args, **kwargs):
    return st.session_state.get('_files', []) if kwargs.get('key') == 'carga_listas_0' else []
with patch('streamlit.file_uploader', side_effect=uploaded):
    exec(compile(Path({str(source)!r}).read_text(encoding='utf-8'), {str(source)!r}, 'exec'))
'''
        app = AppTest.from_string(wrapper, default_timeout=20).run()
        self.assertTrue(app.button(key='limpiar_listas').disabled)
        app.session_state['_files'] = [excel(PLANTILLAS['Intcomex'], [['A', 12, 3]], name='Intcomex.xlsx')]
        app.run()
        app.button(key='procesar_listas').click().run()
        self.assertIn('lote', app.session_state)
        app.session_state['bases_codigos'] = {'conservar': 'base de usuario'}
        app.button(key='limpiar_listas').click().run()
        self.assertFalse(app.exception)
        self.assertNotIn('lote', app.session_state)
        self.assertEqual(app.session_state['version_carga_listas'], 1)
        self.assertEqual(app.session_state['bases_codigos'], {'conservar': 'base de usuario'})
        self.assertTrue(app.button(key='limpiar_listas').disabled)


if __name__ == '__main__':
    unittest.main()

