import streamlit as st
import pandas as pd
import gspread
import json
import plotly.express as px
import plotly.graph_objects as go
import datetime
import os

def format_currency(val, signo=""):
    """Formatea un número a formato LATAM: 1.234,56"""
    if pd.isna(val): return ""
    us_format = f"{val:,.2f}"
    latam_format = us_format.replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{signo} {latam_format}".strip()

# --- PÁGINA Y ESTILOS ---
st.set_page_config(
    page_title="Dashboard de Operaciones",
    page_icon="💸",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS para una apariencia "premium" y moderna
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
    
    /* Fondo principal gris claro (estilo PowerBI) */
    .stApp {
        background-color: #F0F2F5; 
        color: #333333;
        font-family: 'Inter', sans-serif;
    }
    
    /* Panel lateral blanco puro */
    [data-testid="stSidebar"] {
        background-color: #FFFFFF;
        border-right: 1px solid rgba(0, 0, 0, 0.05);
    }
    
    /* Textos generales */
    p, span, div, label {
        color: #555555 !important;
    }

    /* Estilo de los KPI Cards (Tableau/PowerBI style) */
    div[data-testid="metric-container"] {
        background: #FFFFFF;
        border-radius: 16px;
        padding: 24px;
        box-shadow: 0px 4px 10px rgba(0, 0, 0, 0.04);
        text-align: center;
        border: none;
    }
    
    /* Título del KPI (Pequeño, Gris) */
    div[data-testid="stMetricLabel"] {
        justify-content: center;
    }
    div[data-testid="stMetricLabel"] > div {
        color: #555555 !important;
        font-weight: 600;
        font-size: 1.1rem;
    }

    /* Valor numérico del KPI (Grande, Azul Cerúleo) */
    div[data-testid="stMetricValue"] {
        color: #008CC9 !important;
        font-weight: 700;
        font-size: 2.8rem;
        text-align: center;
        justify-content: center;
    }
    
    /* Títulos de secciones */
    h1 {
        color: #333333;
        font-weight: 700;
        margin-bottom: 20px;
    }
    
    h2, h3 {
        color: #333333 !important;
        font-weight: 600;
    }
    
    /* Fondo de los dataframes/tablas en tarjetas blancas */
    .stDataFrame {
        background: #FFFFFF;
        border-radius: 16px;
        padding: 20px;
        box-shadow: 0px 4px 10px rgba(0, 0, 0, 0.04);
        border: none;
    }
    
    /* Contenedores con borde (Cards personalizados) */
    div[data-testid="stVerticalBlockBorderWrapper"] {
        background: #FFFFFF;
        border-radius: 16px;
        padding: 10px;
        box-shadow: 0px 4px 10px rgba(0, 0, 0, 0.04);
        border: none !important;
    }

    /* Adaptaciones para Celulares (Responsive) */
    @media (max-width: 768px) {
        /* Reducir tamaño del valor numérico del KPI */
        div[data-testid="stMetricValue"] {
            font-size: 2rem !important;
        }
        /* Reducir tamaño del título del KPI */
        div[data-testid="stMetricLabel"] > div {
            font-size: 0.9rem !important;
        }
        /* Reducir paddings en móviles */
        div[data-testid="metric-container"] {
            padding: 12px;
        }
        /* Ajustar títulos principales */
        h1 {
            font-size: 1.5rem !important;
        }
        h3 {
            font-size: 1rem !important;
        }
        /* Asegurar que las tarjetas no colapsen incorrectamente */
        div[data-testid="stVerticalBlockBorderWrapper"] {
            padding: 8px;
        }
    }
</style>
""", unsafe_allow_html=True)

# --- FUNCIÓN DE CARGA DE DATOS ---
@st.cache_data(ttl=60) # Cachear datos por 60 segundos
def load_data():
    try:
        creds_file = r'c:\Users\Usuario\Desktop\Antigravity\dashboard-proyecto-496419-349081686770.json'
        
        # Priorizar credenciales en la nube (Streamlit Secrets)
        if "gcp_service_account" in st.secrets:
            gc = gspread.service_account_from_dict(dict(st.secrets["gcp_service_account"]))
        else:
            # Si no estamos en la nube, buscar el archivo local
            if not os.path.exists(creds_file):
                st.error(f"⚠️ No se encontró el archivo de credenciales:\n`{creds_file}`\n\nPara entorno local verificá el archivo. Para entorno web, configura los st.secrets.")
                return pd.DataFrame()
            
            gc = gspread.service_account(filename=creds_file)
        sheet_url = 'https://docs.google.com/spreadsheets/d/1rRsOUQl1N0J5ceenUc2yb-2z0yVmIHcwSfnP_apGbrY/'
        sh = gc.open_by_url(sheet_url)
        
        all_data = []
        
        for worksheet in sh.worksheets():
            dia = worksheet.title
            data = worksheet.get_all_values()
            
            current_empresa = "Desconocida"
            
            for row in data:
                if not row: continue
                
                # Limpiar fila
                row_clean = [str(x).strip() for x in row]
                
                # Detectar si es el nombre de la empresa (columna 1, no es IMPORTE)
                if len(row_clean) > 1 and row_clean[1] and row_clean[1] != 'IMPORTE' and row_clean[2] == '':
                    current_empresa = row_clean[1]
                    continue
                    
                # Si es encabezado, saltar
                if len(row_clean) > 1 and row_clean[1] == 'IMPORTE':
                    continue
                    
                # Si tiene datos (Importe no vacío y distinto de "x" en la primera columna)
                if len(row_clean) > 8 and row_clean[1] != '':
                    importe_str = row_clean[1]
                    beneficiario = row_clean[2]
                    nro_aviso = row_clean[3] if len(row_clean) > 3 else ""
                    concepto = row_clean[4] if len(row_clean) > 4 else ""
                    op = row_clean[5] if len(row_clean) > 5 else ""
                    estado = row_clean[6] if len(row_clean) > 6 else ""
                    banco_origen = row_clean[7] if len(row_clean) > 7 else "" # OBSERVACION es el Banco Origen
                    definicion = row_clean[8] if len(row_clean) > 8 else ""
                    
                    # Detectar Moneda
                    moneda = "ARS"
                    if "USD" in importe_str.upper():
                        moneda = "USD"
                        importe_str = importe_str.upper().replace("USD", "").strip()
                    elif "B$" in importe_str.upper():
                        moneda = "Reales"
                        importe_str = importe_str.upper().replace("B$", "").strip()
                    
                    # Limpiar Importe a formato numérico (puntos miles, coma decimal)
                    importe_num = 0.0
                    if importe_str and importe_str != '-':
                        # Quitar puntos de miles y reemplazar coma decimal por punto
                        try:
                            importe_limpio = importe_str.replace('.', '').replace(',', '.')
                            importe_num = float(importe_limpio)
                        except:
                            importe_num = 0.0
                    
                    # Rellenar definicion vacía si existe beneficiario
                    if not definicion and beneficiario:
                        definicion = "Sin Definición"
                        
                    # Filtrado y normalización estricta de las empresas solicitadas
                    empresa_oficial = None
                    empresa_up = current_empresa.upper()
                    if "EL PATAGONICO" in empresa_up: empresa_oficial = "EL PATAGONICO S.A."
                    elif "TUDEFRIGO ARGENTINA" in empresa_up: empresa_oficial = "TUDEFRIGO ARGENTINA SA"
                    elif "TUDEFRIGO SA (CHILE)" in empresa_up or "CHILE" in empresa_up: empresa_oficial = "TUDEFRIGO SA (CHILE)"
                    elif "ALBERADA" in empresa_up: empresa_oficial = "ALBERADA SA"
                    elif "VESPERA" in empresa_up: empresa_oficial = "VESPERA SA"
                    elif "TRUCK RENT" in empresa_up: empresa_oficial = "TRUCK RENT"
                    elif "RUTA AUSTRAL" in empresa_up: empresa_oficial = "RUTA AUSTRAL"
                    
                    # Solo agregar si es una empresa permitida y tiene datos válidos
                    if empresa_oficial and (importe_num > 0 or beneficiario):
                        all_data.append({
                            "Día": dia,
                            "Empresa": empresa_oficial,
                            "Moneda": moneda,
                            "IMPORTE": importe_num,
                            "BENEFICIARIO": beneficiario,
                            "DEFINICION": definicion,
                            "Banco Origen (Observaciones)": banco_origen,
                            "Estado": estado,
                            "Nro_Aviso": nro_aviso,
                            "Concepto": concepto,
                            "OP": op
                        })
                    
        df = pd.DataFrame(all_data)
        return df
    except FileNotFoundError:
        st.error("⚠️ No se encontró el archivo de credenciales de Google. Verificá que exista en la carpeta del proyecto.")
        return pd.DataFrame()
    except gspread.exceptions.SpreadsheetNotFound:
        st.error("⚠️ No se encontró la hoja de cálculo. Verificá que la URL sea correcta y que la cuenta de servicio tenga permisos.")
        return pd.DataFrame()
    except Exception as e:
        st.error(f"⚠️ Error al cargar los datos: {e}")
        return pd.DataFrame()

# --- PRE-PROCESAMIENTO DE CLICKS (antes de renderizar widgets) ---
if "_pending_empresa" in st.session_state:
    st.session_state["sb_empresa"] = st.session_state.pop("_pending_empresa")
if "_pending_benef" in st.session_state:
    st.session_state["sb_benef"] = st.session_state.pop("_pending_benef")
if st.session_state.get("_pending_clear"):
    st.session_state.pop("_pending_clear")
    st.session_state["sb_dia"] = "Todos los Días"
    st.session_state["sb_empresa"] = "Todas las Empresas"
    st.session_state["sb_obs"] = "Todos los Bancos"
    st.session_state["sb_benef"] = "Todos los Beneficiarios"

# --- INTERFAZ DE USUARIO ---
st.title("💸 Dashboard Interactivo de Operaciones")
st.markdown("Monitor multi-empresa de transferencias y pagos. **Ejecución local y segura.**")

with st.spinner('Conectando de forma segura a Google Sheets...'):
    df_raw = load_data()

if not df_raw.empty:
    # --- INICIALIZAR ESTADOS ---
    if "sb_dia" not in st.session_state: st.session_state["sb_dia"] = "Todos los Días"
    if "sb_empresa" not in st.session_state: st.session_state["sb_empresa"] = "Todas las Empresas"
    if "sb_obs" not in st.session_state: st.session_state["sb_obs"] = "Todos los Bancos"
    if "sb_benef" not in st.session_state: st.session_state["sb_benef"] = "Todos los Beneficiarios"

    # --- SIDEBAR: solo Banco Origen, Beneficiario, Limpiar ---
    st.sidebar.title("🎛️ Filtros")
    st.sidebar.markdown("Filtra por banco o beneficiario. **Seleccioná una empresa en el gráfico de dona.**")

    monedas_unicas = ['ARS']
    if 'USD' in df_raw['Moneda'].values: monedas_unicas.append('USD')
    if 'Reales' in df_raw['Moneda'].values: monedas_unicas.append('Reales')
    empresas_todas = ['Todas las Empresas'] + sorted(df_raw['Empresa'].unique().tolist())
    # Widget oculto para empresa — se controla desde los botones de la dona
    with st.sidebar.container():
        st.markdown('<div style="height:0;overflow:hidden;margin:0;padding:0">', unsafe_allow_html=True)
        empresa_sel = st.selectbox("Empresa:", empresas_todas, key="sb_empresa", label_visibility="collapsed")
        st.markdown('</div>', unsafe_allow_html=True)

    # Cascada: filtrar opciones de banco/beneficiario
    df_opciones = df_raw.copy()
    if empresa_sel != 'Todas las Empresas':
        df_opciones = df_opciones[df_opciones['Empresa'] == empresa_sel]

    bancos_disponibles = df_opciones[df_opciones['Banco Origen (Observaciones)'] != '']['Banco Origen (Observaciones)'].unique().tolist()
    obs_unicas = ['Todos los Bancos'] + sorted(bancos_disponibles)
    obs_sel = st.sidebar.selectbox("Banco Origen:", obs_unicas, key="sb_obs")

    benef_disponibles = df_opciones[df_opciones['BENEFICIARIO'] != '']['BENEFICIARIO'].unique().tolist()
    benef_unicas = ['Todos los Beneficiarios'] + sorted(benef_disponibles)
    benef_sel = st.sidebar.selectbox("Beneficiario:", benef_unicas, key="sb_benef")

    if st.sidebar.button("🧹 Limpiar Filtros"):
        st.session_state["_pending_clear"] = True
        st.rerun()

    # --- LAYOUT PRINCIPAL ---
    col_left, col_right = st.columns([1, 1])
    COLOR_PALETTE = ['#008CC9', '#F97B72', '#F7B789', '#5B516D', '#B3A1C6', '#4ECDC4', '#FF6B6B', '#95E1D3']

    with col_right:
        # --- FILA 1: Filtros Día + Moneda ---
        fc1, fc2 = st.columns(2)
        with fc1:
            dias_unicos = ['Todos los Días'] + sorted(df_raw['Día'].unique().tolist())
            dia_sel = st.selectbox("📅 Día / Hoja:", dias_unicos, key="sb_dia")
        with fc2:
            moneda_sel = st.selectbox("💱 Moneda:", monedas_unicas)

    # --- APLICAR TODOS LOS FILTROS ---
    signo = "U$D" if moneda_sel == "USD" else ("R$" if moneda_sel == "Reales" else "$")
    df_filtered = df_raw.copy()
    df_filtered = df_filtered[df_filtered['Moneda'] == moneda_sel]
    if dia_sel != 'Todos los Días': df_filtered = df_filtered[df_filtered['Día'] == dia_sel]
    if empresa_sel != 'Todas las Empresas': df_filtered = df_filtered[df_filtered['Empresa'] == empresa_sel]
    if obs_sel != 'Todos los Bancos': df_filtered = df_filtered[df_filtered['Banco Origen (Observaciones)'] == obs_sel]
    if benef_sel != 'Todos los Beneficiarios': df_filtered = df_filtered[df_filtered['BENEFICIARIO'] == benef_sel]

    with col_left:
        # --- DONA: Fondos por Empresa (FILTRO PRINCIPAL) ---
        with st.container(border=True):
            # Título con indicador de filtro activo
            if empresa_sel != 'Todas las Empresas':
                st.markdown(f"<h3 style='text-align:center;font-size:1.1rem;color:#333;'>Fondos por Empresa — <span style='color:#008CC9'>{empresa_sel}</span></h3>", unsafe_allow_html=True)
            else:
                st.markdown("<h3 style='text-align:center;font-size:1.1rem;color:#333;'>Fondos por Empresa</h3>", unsafe_allow_html=True)

            # Dona siempre muestra TODAS las empresas (para que se pueda hacer clic)
            df_dona_base = df_raw[df_raw['Moneda'] == moneda_sel].copy()
            if dia_sel != 'Todos los Días':
                df_dona_base = df_dona_base[df_dona_base['Día'] == dia_sel]
            suma_empresa = df_dona_base.groupby('Empresa')['IMPORTE'].sum().reset_index()

            if not suma_empresa.empty and suma_empresa['IMPORTE'].sum() > 0:
                # Resaltar empresa seleccionada con pull
                pull_values = [0.08 if (empresa_sel != 'Todas las Empresas' and row['Empresa'] == empresa_sel) else 0 for _, row in suma_empresa.iterrows()]

                # Colores: dimmed para no seleccionadas
                if empresa_sel != 'Todas las Empresas':
                    colors = []
                    for i, row in enumerate(suma_empresa.itertuples()):
                        base = COLOR_PALETTE[i % len(COLOR_PALETTE)]
                        if row.Empresa == empresa_sel:
                            colors.append(base)
                        else:
                            # Convertir hex a rgba con 35% opacidad
                            r, g, b = int(base[1:3], 16), int(base[3:5], 16), int(base[5:7], 16)
                            colors.append(f"rgba({r},{g},{b},0.3)")
                else:
                    colors = COLOR_PALETTE[:len(suma_empresa)]

                fig_empresa = px.pie(suma_empresa, names='Empresa', values='IMPORTE', hole=0.45)
                fig_empresa.update_traces(
                    pull=pull_values,
                    textposition='inside', textinfo='percent',
                    hovertemplate='<b>%{label}</b><br>Importe: %{value:,.2f}<br>%{percent}<extra></extra>',
                    marker=dict(colors=colors, line=dict(color='#FFFFFF', width=2))
                )
                fig_empresa.update_layout(
                    plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                    margin=dict(t=5, b=5, l=5, r=5), height=320,
                    legend=dict(orientation="v", yanchor="middle", y=0.5, xanchor="left", x=-0.05, font=dict(size=10)),
                    showlegend=True
                )
                st.plotly_chart(fig_empresa, use_container_width=True, key="chart_empresa")

                # Botones de selección de empresa debajo de la dona
                empresas_lista = sorted(suma_empresa['Empresa'].tolist())
                cols_emp = st.columns(min(len(empresas_lista), 4))
                for i, emp in enumerate(empresas_lista):
                    with cols_emp[i % min(len(empresas_lista), 4)]:
                        btn_type = "primary" if empresa_sel == emp else "secondary"
                        if st.button(emp, key=f"btn_emp_{i}", use_container_width=True, type=btn_type):
                            if empresa_sel == emp:
                                st.session_state["_pending_empresa"] = "Todas las Empresas"
                            else:
                                st.session_state["_pending_empresa"] = emp
                            st.rerun()
            else:
                st.info("No hay datos de empresas.")

        # --- DONA: Principales Beneficiarios ---
        with st.container(border=True):
            st.markdown("<h3 style='text-align:center;font-size:1.1rem;color:#333;'>Principales Beneficiarios</h3>", unsafe_allow_html=True)
            benef_def = df_filtered.groupby('BENEFICIARIO')['IMPORTE'].sum().reset_index().sort_values(by='IMPORTE', ascending=False)
            if not benef_def.empty and benef_def['IMPORTE'].sum() > 0:
                top_benef = benef_def.head(10)
                fig_benef = px.pie(top_benef, names='BENEFICIARIO', values='IMPORTE', hole=0.45, color_discrete_sequence=COLOR_PALETTE)
                fig_benef.update_traces(
                    textposition='inside', textinfo='percent',
                    hovertemplate='<b>%{label}</b><br>Importe: %{value:,.2f}<br>%{percent}<extra></extra>',
                    marker=dict(line=dict(color='#FFFFFF', width=2))
                )
                fig_benef.update_layout(
                    plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                    margin=dict(t=5, b=5, l=5, r=5), height=320,
                    legend=dict(orientation="v", yanchor="middle", y=0.5, xanchor="left", x=-0.05, font=dict(size=9)),
                    showlegend=True
                )
                st.plotly_chart(fig_benef, use_container_width=True, key="chart_benef")
            else:
                st.info("No hay beneficiarios para los filtros seleccionados.")

    with col_right:
        # --- FILA 2: KPIs ---
        total_importe = df_filtered['IMPORTE'].sum()
        total_operaciones = len(df_filtered[df_filtered['IMPORTE'] > 0])
        avg_operacion = total_importe / total_operaciones if total_operaciones > 0 else 0

        kpi_c1, kpi_c2 = st.columns(2)
        with kpi_c1:
            with st.container(border=True):
                st.metric(label=f"Monto Total ({dia_sel})", value=format_currency(total_importe, signo))
        with kpi_c2:
            with st.container(border=True):
                st.metric(label="Promedio por Op.", value=format_currency(avg_operacion, signo))

        kpi_c3, kpi_c4 = st.columns(2)
        with kpi_c3:
            with st.container(border=True):
                st.metric(label="Total Operaciones", value=f"{total_operaciones:,}".replace(",", "."))
        with kpi_c4:
            with st.container(border=True):
                st.metric(label="Empresas Activas", value=str(df_filtered['Empresa'].nunique()))

        # --- FILA 3: Gráfico de Área ---
        with st.container(border=True):
            st.markdown(f"<h3 style='text-align:center;font-size:1.1rem;color:#333;'>Total por Día ({moneda_sel})</h3>", unsafe_allow_html=True)
            suma_dia = df_filtered.groupby('Día')['IMPORTE'].sum().reset_index()
            if not suma_dia.empty:
                fig_dia = px.area(suma_dia, x='Día', y='IMPORTE', template="plotly_white", color_discrete_sequence=['#008CC9'])
                fig_dia.update_traces(hovertemplate='<b>%{x}</b><br>Total: %{y:,.2f}<extra></extra>', line=dict(width=2.5), fillcolor='rgba(0,140,201,0.15)')
                fig_dia.update_layout(plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)", separators=",.", margin=dict(t=10, b=10, l=10, r=10), xaxis_title="", yaxis_title="", height=300)
                st.plotly_chart(fig_dia, use_container_width=True, key="chart_dia")
            else:
                st.info("No hay datos diarios.")

    # --- TABLA DE DATOS ---
    st.markdown("### 📋 Registro de Operaciones")
    df_final = df_filtered.copy()
    if not df_final.empty:
        df_final['IMPORTE'] = df_final['IMPORTE'].apply(lambda x: format_currency(x, signo))
    st.dataframe(df_final, use_container_width=True, hide_index=True)

else:
    st.info("No hay datos para mostrar o la hoja de cálculo está vacía.")
