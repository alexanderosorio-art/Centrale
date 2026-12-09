"""Interfaz Streamlit. Reglas de mayoristas en providers/."""
import hashlib
import pandas as pd
import streamlit as st
from common import calcular_expiry_date, formatear_expiry_date, normalizar_columna, consolidar, preparar_vista
from file_readers import obtener_nombres_hojas, sugerir_hojas
from exports import generar_excel, boton_copiar_excel, boton_copiar_pn
from processing import detectar_proveedor_lote, moneda_predeterminada, procesar_archivos
from providers import PROVEEDORES_CONFIGURADOS, PROVEEDORES_SIN_REGLAS, OPCIONES_PROVEEDORES, REGISTRO
from providers.nexsys import es_catalogo
from ui import iniciar_interfaz, mostrar_pasos, AYUDA_ARCHIVOS, ayuda_proveedor

iniciar_interfaz()
st.title('Price List Normalizer')
st.caption('Ordena tus listas y prepara un único resultado para el CRM.')
pagina = st.sidebar.radio('Página', ['Convertir listas', 'Bases de códigos', 'Estadísticas'], key='pagina')
if pagina == 'Estadísticas':
    from stats_page import mostrar_estadisticas
    mostrar_estadisticas()
    st.stop()
if pagina == 'Bases de códigos':
    from catalog_page import mostrar_bases
    mostrar_bases()
    st.stop()
modo = 'Listas de precios'  # El modo stock se conserva para reactivarlo más adelante.
if modo == 'Lista de stock':
    from stock_reader import procesar_stock
    st.info('Resultados separados para Ingram y Compusoluciones. Se conservan las 10 columnas, sin completar precios, moneda, fecha ni otros datos ausentes. Esto no actualiza el CRM automáticamente.')
    inventarios = st.file_uploader('Subir inventarios de marca', type=['xlsx'], accept_multiple_files=True, key='stock_archivos')
    hojas_stock_por_archivo = {}
    if inventarios:
        st.caption('Elige la hoja correspondiente al mayorista. Solo se procesarán las hojas que selecciones.')
        for indice, inventario in enumerate(inventarios):
            try:
                nombres_hojas = obtener_nombres_hojas(inventario)
                hojas_iniciales = nombres_hojas if len(nombres_hojas) == 1 else []
                elegidas = st.multiselect(
                    f'Hojas a procesar — {inventario.name}',
                    options=nombres_hojas,
                    default=hojas_iniciales,
                    key=f'hojas_stock_{indice}_{hashlib.sha256(inventario.getvalue()).hexdigest()[:12]}',
                    help='Selecciona la hoja del proveedor que quieres preparar.',
                )
                hojas_stock_por_archivo[indice] = list(elegidas)
            except Exception as error:
                st.warning(f'No se pudieron leer las hojas de {inventario.name}: {error}')
    firma_stock = tuple((a.name, hashlib.sha256(a.getvalue()).hexdigest()) for a in inventarios)
    if st.session_state.get('firma_stock') != firma_stock:
        st.session_state['firma_stock'] = firma_stock
        st.session_state.pop('resultado_stock', None)
        for clave in list(st.session_state):
            if clave.startswith('editor_stock_'):
                del st.session_state[clave]
    if st.button('Procesar inventario'):
        if inventarios:
            if any(not hojas for hojas in hojas_stock_por_archivo.values()):
                st.warning('Selecciona al menos una hoja de cada inventario antes de procesar.')
            else:
                st.session_state['resultado_stock'] = procesar_stock(
                    inventarios, hojas_por_archivo=hojas_stock_por_archivo)
        else:
            st.warning('Sube un inventario primero.')
    if 'resultado_stock' in st.session_state:
        resumen_stock, separados = st.session_state['resultado_stock']
        st.dataframe(resumen_stock, hide_index=True)
        for mayorista, datos_stock in separados.items():
            st.subheader(mayorista)
            st.caption('Puedes desmarcar filas para excluirlas. No se suman ni fusionan productos repetidos.')
            if mayorista == 'Compusoluciones':
                st.warning('Esta hoja no informa código del proveedor: provider_code queda vacío. Confirma que el destino admite identificar por PN antes de cargar al CRM.')
            repetidos_stock = datos_stock.duplicated(subset=['provider_code', 'mpn'], keep=False)
            if repetidos_stock.any():
                st.warning('Hay identificadores repetidos. Revisa las filas antes de copiar; no se eligió ni sumó stock automáticamente.')
            revision_stock = datos_stock.copy()
            revision_stock.insert(0, 'Incluir', True)
            elegido_stock = st.data_editor(revision_stock, hide_index=True, disabled=list(datos_stock.columns),
                key='editor_stock_' + mayorista, column_config={'Incluir': st.column_config.CheckboxColumn('Incluir')})
            final_stock = elegido_stock.loc[elegido_stock['Incluir']].drop(columns='Incluir')
            st.write(f'{len(final_stock)} productos seleccionados')
            if not final_stock.empty:
                descarga_stock, copia_stock = st.columns([2, 1])
                with descarga_stock:
                    st.download_button('Descargar inventario de ' + mayorista, generar_excel(final_stock),
                        file_name='Stock ' + mayorista + '.xlsx', key='descarga_stock_' + mayorista)
                with copia_stock:
                    boton_copiar_excel(final_stock)
    st.stop()
st.subheader('1. Agrega tus listas')


def limpiar_listas():
    # Cambiar la clave reinicia el cargador sin modificar su valor directamente.
    st.session_state['version_carga_listas'] = st.session_state.get('version_carga_listas', 0) + 1
    for clave in list(st.session_state):
        if clave in ('lote', 'firma_lote', 'archivos_deteccion', 'usar_vigencia_seleccionada') or clave.startswith(('hojas_proveedor_', 'editor_conflictos_', 'resolver_')):
            del st.session_state[clave]


archivos = st.file_uploader('Subir listas de precios del mismo proveedor',
                           type=['xlsx', 'xls', 'csv', 'pdf'], accept_multiple_files=True, help=AYUDA_ARCHIVOS,
                           key=f"carga_listas_{st.session_state.get('version_carga_listas', 0)}")
archivos = list(archivos)
st.markdown('<style>.st-key-limpiar_listas button { min-height: 3rem; }</style>', unsafe_allow_html=True)
st.button('Limpiar listas', key='limpiar_listas', icon='🗑️', width='stretch',
          disabled=not archivos, on_click=limpiar_listas,
          help='Retira todos los archivos cargados y limpia el resultado para comenzar una nueva lista.')
if archivos:
    st.caption(f'{len(archivos)} archivo(s) cargado(s) · {sum(a.size if hasattr(a, "size") else len(a.getvalue()) for a in archivos) / 1048576:.1f} MB en total')
else:
    st.caption('Arrastra aquí tus archivos o selecciónalos desde tu computador. Puedes combinar varias listas del mismo mayorista.')
import_hash_archivos = tuple(hashlib.sha256(a.getvalue()).hexdigest() for a in archivos)
firma_deteccion = tuple((a.name, huella) for a, huella in zip(archivos, import_hash_archivos))
proveedor_detectado, estado_deteccion = detectar_proveedor_lote([a.name for a in archivos])
if st.session_state.get('archivos_deteccion') != firma_deteccion:
    st.session_state['archivos_deteccion'] = firma_deteccion
    st.session_state['proveedor_lista'] = proveedor_detectado
    st.session_state['confirmar_proveedor_archivos'] = False
    if estado_deteccion == 'detectado':
        st.session_state[f'moneda_lista_{proveedor_detectado}'] = moneda_predeterminada(proveedor_detectado)
proveedor = st.selectbox(
    'Proveedor',
    OPCIONES_PROVEEDORES,
    key='proveedor_lista',
    help=ayuda_proveedor(st.session_state.get('proveedor_lista')),
    on_change=lambda: st.session_state.update(confirmar_proveedor_archivos=False),
)
proveedor_confirmado = True
if archivos:
    if estado_deteccion == 'detectado':
        if proveedor == proveedor_detectado:
            st.caption(f'Mayorista detectado por el nombre del archivo: {proveedor_detectado}. Puedes corregirlo en el selector.')
        else:
            st.caption(f'Nombre del archivo: {proveedor_detectado}. Se usará tu selección manual: {proveedor}.')
    elif estado_deteccion == 'conflicto':
        st.warning('Los nombres contienen varios mayoristas o corresponden a proveedores distintos. Retira los archivos de otro proveedor o corrige y confirma la selección.')
        proveedor_confirmado = st.checkbox(
            'Confirmo que todos los archivos pertenecen al proveedor seleccionado',
            key='confirmar_proveedor_archivos',
        )
    else:
        if proveedor == 'Seleccionar...':
            st.info('Selecciona el mayorista para continuar.')
catalogos_temporales = st.session_state.get('bases_codigos', {})
if proveedor in ('Intcomex', 'Ingram', 'Tecnoglobal', 'Nexsys'):
    st.caption('La base pública de códigos de este mayorista se usa automáticamente cuando falta el SKU. Solo contiene PN, código y nombre opcional; no incluye precios ni stock.')
if proveedor in PROVEEDORES_SIN_REGLAS:
    st.info(getattr(REGISTRO[proveedor], 'AVISO_PENDIENTE',
        f'{proveedor}: esta opción ya está disponible, pero todavía no tiene reglas '
        'de lectura configuradas. Para evitar inventar o asignar mal datos, necesitamos '
        'revisar una lista de ejemplo antes de habilitar su procesamiento.'
    ))
hojas_por_archivo = {}
seleccion_hojas_incompleta = False
if archivos:
    st.subheader('Hojas del Excel')
    for indice_archivo, archivo in enumerate(archivos):
        if not archivo.name.lower().endswith(('.xlsx', '.xls')):
            continue
        try:
            nombres_hojas = obtener_nombres_hojas(archivo)
        except Exception as error:
            st.warning(f'No se pudieron leer las hojas de {archivo.name}: {error}')
            seleccion_hojas_incompleta = True
            continue
        if len(nombres_hojas) == 1:
            hojas_por_archivo[indice_archivo] = list(nombres_hojas)
            continue
        huella = hashlib.sha256(f'{indice_archivo}:{archivo.name}:{import_hash_archivos[indice_archivo]}'.encode('utf-8')).hexdigest()[:16]
        hojas_recomendadas = sugerir_hojas(nombres_hojas, proveedor)
        elegidas = st.multiselect(
            f'Hojas a procesar — {archivo.name}', options=nombres_hojas,
            default=hojas_recomendadas, key=f'hojas_proveedor_{proveedor}_{huella}',
            help='En archivos con varios mayoristas se sugieren las hojas del proveedor seleccionado. Puedes agregar hojas o quitarlas con ×. Procesa cada proveedor por separado.',
        )
        hojas_por_archivo[indice_archivo] = list(elegidas)
        if hojas_recomendadas != nombres_hojas and hojas_recomendadas:
            st.caption(f'Hoja sugerida: {", ".join(hojas_recomendadas)}. Puedes cambiar la selección.')
        if not elegidas:
            st.warning(f'Selecciona al menos una hoja de {archivo.name} para procesar.')
            seleccion_hojas_incompleta = True
        else:
            with st.expander(f'Vista previa de {elegidas[0]}'):
                archivo.seek(0)
                vista_previa = pd.read_excel(archivo, sheet_name=elegidas[0], header=None, nrows=18).fillna('').astype(str)
                st.dataframe(vista_previa, hide_index=True)
                archivo.seek(0)
if proveedor == 'Gerona':
    st.warning('Gerona: este catálogo no informa stock; quantity queda vacío, no en cero. Se usa Precio Lista (sin IVA), CodigoSKU como código y Modelo como PN. Confirma que el CRM acepta cantidad vacía antes de cargar.')
catalogo_nexsys = False
if proveedor == 'Nexsys':
    for archivo in archivos:
        if archivo.name.lower().endswith('.xlsx'):
            try:
                catalogo_nexsys = catalogo_nexsys or es_catalogo(obtener_nombres_hojas(archivo))
            except Exception:
                pass  # El procesamiento reportará el error del archivo.
    if catalogo_nexsys:
        st.info('Catálogo Hardware Nexsys: solo hojas autorizadas y productos en USD. Se excluyen EPSON y filas CLP; no se convierten precios. HP Poly incluye promociones y Lenovo limita el stock promocional a sus unidades disponibles. Jabra usa el precio certificado autorizado.')
        st.session_state[f'moneda_lista_{proveedor}'] = 'USD'
st.subheader('2. Revisa moneda y vigencia')
st.session_state.setdefault(f'moneda_lista_{proveedor}', moneda_predeterminada(proveedor))
opciones_moneda, opciones_fecha = st.columns([1, 2])
with opciones_moneda:
    moneda_valor = st.selectbox(
    'Moneda de la lista', ['USD', 'CLP'],
    key=f'moneda_lista_{proveedor}',
    disabled=catalogo_nexsys,
    help='Se aplica al lote, sin convertir importes. Excepciones: el catálogo Nexsys conserva USD; las plantillas Linksys y Cyber de Tecnoglobal conservan la moneda explícita del archivo.',
)
if proveedor == 'Kepler':
    if any('PREVENTA' in normalizar_columna(a.name) for a in archivos):
        st.warning('Lista de preventa: se copiarán las cantidades indicadas en el archivo. No representan stock inmediato y no se asignará un plazo de entrega si no está informado.')
permitir_pn = proveedor == 'Nexsys'  # Equivalencia confirmada por el usuario.
with opciones_fecha:
    fecha = st.date_input('Fecha de vigencia', value=calcular_expiry_date(proveedor),
        key=f'vigencia_{proveedor}',
        help='Coimco, Fujicorp, Kepler, Facciatech, Demco y Gerona: hoy más 14 días, aunque pase al mes siguiente. Los demás: hoy más 14 días, limitado al último día de lunes a viernes del mes, sin considerar feriados. Hora: 12:00. Puedes cambiar la fecha.')

# Evitar que se descarguen resultados de archivos, hojas, proveedor o fecha anteriores.
firma = (
    proveedor, moneda_valor, permitir_pn, str(fecha), proveedor_confirmado,
    tuple((a.name, import_hash_archivos[i]) for i, a in enumerate(archivos)),
    tuple((i, tuple(hojas)) for i, hojas in sorted(hojas_por_archivo.items())),
    tuple((p, len(c)) for p, c in catalogos_temporales.items()),
)
if st.session_state.get('firma_lote') != firma:
    st.session_state.pop('lote', None)
    st.session_state.pop('usar_vigencia_seleccionada', None)
    st.session_state['firma_lote'] = firma
    for clave in list(st.session_state):
        if clave.startswith(('elegir_sku_', 'resolver_conflicto_')):
            del st.session_state[clave]

if st.button('Procesar listas', key='procesar_listas', type='primary',
    use_container_width=True,
    help='Combina las listas del mayorista seleccionado. Los SKU con diferencias se pueden revisar en el resultado.'):
    if not archivos:
        st.warning('Primero debes subir una o más listas de precios.')
    elif proveedor == 'Seleccionar...':
        st.warning('Primero debes seleccionar un proveedor.')
    elif not proveedor_confirmado:
        st.warning('Revisa los archivos y confirma que pertenecen al proveedor seleccionado antes de procesar.')
    elif proveedor not in PROVEEDORES_CONFIGURADOS and any(not hasattr(a, 'tabla_pegada') for a in archivos):
        st.warning(
            f'{proveedor} todavía no tiene reglas de procesamiento configuradas. '
            'No se generó ningún resultado.'
        )
    elif seleccion_hojas_incompleta:
        st.warning('Selecciona al menos una hoja válida antes de procesar.')
    else:
        st.session_state.pop('usar_vigencia_seleccionada', None)
        with st.spinner('Leyendo archivos y preparando el resultado para el CRM…'):
            st.session_state['lote'] = procesar_archivos(
                archivos, fecha, proveedor, moneda_valor, permitir_pn,
                hojas_por_archivo=hojas_por_archivo,
                catalogos_temporales=catalogos_temporales,
            )
            from stats_page import registrar_proceso
            registrar_proceso(st.session_state['lote'][0], proveedor)

if 'lote' in st.session_state:
    resumen, combinado = st.session_state['lote']
    pn_pendientes = resumen.attrs.get('pn_pendientes', [])
    fecha_seleccionada = formatear_expiry_date(fecha)
    vigencias_originales = combinado['expiry_date'].dropna().unique() if not combinado.empty else []
    if any(str(v) != fecha_seleccionada for v in vigencias_originales):
        if not st.session_state.get('usar_vigencia_seleccionada', False):
            st.warning(
                'La vigencia del proveedor (' + ', '.join(map(str, vigencias_originales)) +
                ') es distinta de la seleccionada (' + fecha_seleccionada + '). '
                'Puedes conservarla o aplicar tu fecha a todo el resultado.'
            )
            if st.button('Aplicar la fecha seleccionada: ' + fecha.strftime('%d-%m-%Y'),
                         key='aplicar_vigencia_seleccionada'):
                st.session_state['usar_vigencia_seleccionada'] = True
                st.rerun()
        else:
            combinado = combinado.copy()
            combinado['expiry_date'] = fecha_seleccionada
            st.success('Se aplicó tu fecha seleccionada a la vista previa, la copia y el Excel descargable: ' + fecha_seleccionada)
            if st.button('Restaurar vigencia del proveedor', key='restaurar_vigencia_proveedor'):
                st.session_state.pop('usar_vigencia_seleccionada', None)
                st.rerun()
    indicador_archivos, indicador_productos, indicador_errores, indicador_pendientes = st.columns(4)
    indicador_archivos.metric('Archivos procesados', int((resumen['Estado'] != 'Error').sum()))
    indicador_productos.metric('Productos válidos', len(combinado))
    indicador_errores.metric('Archivos con errores', int((resumen['Estado'] == 'Error').sum()))
    indicador_pendientes.metric('PN pendientes de código', len(pn_pendientes))
    if pn_pendientes:
        with st.expander(f'Códigos pendientes · {len(pn_pendientes)} PN', expanded=True):
            st.caption('Estas referencias no tienen un código único en la base. Copia los PN para solicitar los códigos a la marca.')
            st.text_area('PN para solicitar códigos', '\n'.join(pn_pendientes), height=180,
                         key='vista_pn_pendientes_' + hashlib.sha256('\n'.join(pn_pendientes).encode()).hexdigest()[:12],
                         disabled=True)
            boton_copiar_pn(pn_pendientes)
    vigencias = combinado['expiry_date'].dropna().unique() if not combinado.empty else []
    st.info('Vigencia aplicada: ' + (', '.join(map(str, vigencias)) if len(vigencias) else formatear_expiry_date(fecha)))
    if len(vigencias):
        from datetime import datetime
        if any(datetime.strptime(str(v), '%d-%m-%Y  %H:%M').date() < datetime.now().date() for v in vigencias):
            st.warning('El resultado contiene una lista vencida. Se conservó la fecha del proveedor; confirma su vigencia antes de cargarla al CRM.')
    with st.expander('Detalle por archivo', expanded=(resumen['Estado'] == 'Error').any()):
        st.dataframe(resumen, hide_index=True)
        st.download_button('Descargar resumen CSV', resumen.to_csv(index=False).encode('utf-8-sig'),
                           file_name='Resumen de listas.csv', mime='text/csv')
    errores = (resumen['Estado'] == 'Error').sum()
    if errores:
        st.warning(f'{errores} archivo(s) no pudieron procesarse. El consolidado solo incluye los archivos procesados.')
    if combinado.empty:
        st.warning('No hay productos válidos para generar el Excel CRM.')
    else:
        limpios, conflictos, repetidos = consolidar(combinado)
        st.write(f"Filas válidas: {len(combinado)} · Duplicados idénticos eliminados: {repetidos} · "
                 f"SKU con diferencias: {conflictos['provider_code'].nunique()}")
        # Solo se agregan SKU conflictivos cuando el usuario elige explícitamente
        # una fila. Las ediciones se aplican al resultado, no al archivo de origen.
        seleccionados = [limpios]
        sin_resolver = []
        if not conflictos.empty:
            st.subheader('Revisar SKU con diferencias')
            st.caption(
                'Puedes corregir los campos directamente. Marca “Conservar” en exactamente '
                'una fila por SKU. No se completan datos automáticamente. El Excel original no se modifica.'
            )
            for sku, grupo in conflictos.groupby('provider_code', sort=False):
                st.write('SKU en conflicto: ' + str(sku))
                editor = preparar_vista(grupo).copy()
                editor.insert(0, 'Conservar', False)
                clave_editor = 'resolver_conflicto_' + hashlib.sha256(
                    str(sku).encode('utf-8')
                ).hexdigest()[:16]
                editado = st.data_editor(
                    editor,
                    hide_index=True,
                    key=clave_editor,
                    num_rows='fixed',
                    disabled=['Archivo de origen'],
                    column_order=['Conservar'] + [
                        columna for columna in editor.columns if columna != 'Conservar'
                    ],
                    column_config={
                        'Conservar': st.column_config.CheckboxColumn(
                            'Conservar',
                            help='Selecciona exactamente una fila para este SKU.',
                            default=False,
                        )
                    },
                )
                elegidas = editado[editado['Conservar']]
                if len(elegidas) == 1:
                    seleccionados.append(elegidas.drop(columns=['Conservar']))
                else:
                    sin_resolver.append(str(sku))

        final = pd.concat(seleccionados, ignore_index=True).drop(
            columns=['Archivo de origen', 'Conservar'], errors='ignore'
        )
        if sin_resolver:
            st.warning(
                f"{len(sin_resolver)} SKU siguen sin resolverse y se excluirán del resultado. "
                'Para incluir uno, marca una sola fila en su tabla.'
            )
        elif not conflictos.empty:
            st.success('Todos los SKU con diferencias tienen una fila elegida para el resultado.')

        codigos_repetidos = final['provider_code'].duplicated(keep=False)
        if codigos_repetidos.any():
            st.error(
                'Hay provider_code repetidos después de las correcciones. Ajusta los códigos '
                'en las tablas de revisión antes de descargar o copiar.'
            )
        st.subheader('3. Tu resultado para el CRM')
        st.write(f'{len(final)} productos listos para descargar')
        st.dataframe(preparar_vista(final), hide_index=True)
        if not final.empty and not codigos_repetidos.any():
            col_descarga, col_copiar = st.columns(2)
            with col_descarga:
                st.download_button('Descargar archivo listo para CRM', generar_excel(final),
                    file_name='Directo para cargar al CRM.xlsx',
                    use_container_width=True,
                    help='Descarga las 10 columnas del CRM con encabezados. Los SKU sin resolver quedan fuera.',
                    mime='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
            with col_copiar:
                boton_copiar_excel(final)
        elif final.empty:
            st.warning('No quedaron productos sin conflictos para generar el Excel CRM.')

