import streamlit as st
import geopandas as gpd
import folium
from streamlit_folium import st_folium
from sqlalchemy import create_engine, text
import requests
import zipfile
import io
import os
import shutil

# --- CONFIGURACIÓN ---
DB_CONFIG = {
    "host": "localhost",
    "port": "5433",  
    "database": "nyc",
    "user": "postgres",
    "password": "postgres"
}
DATA_URL = "https://www.uhu.es/jluis.dominguez/AGI/andalucia-landuse.shp.zip"
CONN_STR = f"postgresql://{DB_CONFIG['user']}:{DB_CONFIG['password']}@{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['database']}"

# --- GESTIÓN DE ESTADO (Para que el mapa no desaparezca) ---
if 'visualizar' not in st.session_state:
    st.session_state.visualizar = False
if 'datos_cargados' not in st.session_state:
    st.session_state.datos_cargados = False

# --- FUNCIONES ---

def get_engine():
    return create_engine(CONN_STR)

def cargar_datos_etl():
    """Descarga, descomprime y sube a BD (ETL completo)"""
    temp_dir = "temp_etl_data"
    try:
        # 1. Descarga
        with st.spinner("Descargando archivo ZIP..."):
            r = requests.get(DATA_URL)
            r.raise_for_status()
            
        # 2. Descompresión
        if os.path.exists(temp_dir): shutil.rmtree(temp_dir)
        os.makedirs(temp_dir)
        
        with zipfile.ZipFile(io.BytesIO(r.content)) as z:
            z.extractall(temp_dir)
            
        # 3. Buscar SHP
        shp_file = None
        for root, _, files in os.walk(temp_dir):
            for f in files:
                if f.endswith(".shp"):
                    shp_file = os.path.join(root, f)
                    break
        
        if not shp_file:
            st.error("Error: No se encontró un archivo .shp en el ZIP.")
            return

        # 4. Procesamiento y Carga
        with st.spinner("Procesando geometrías y subiendo a PostGIS..."):
            gdf = gpd.read_file(shp_file)
            # Filtrar columnas requeridas
            if {'fclass', 'name', 'geometry'}.issubset(gdf.columns):
                gdf = gdf[['fclass', 'name', 'geometry']]
            
            engine = get_engine()
            gdf.to_postgis("andalucia_usos_suelo", engine, if_exists='replace', index=False)
            
        st.session_state.datos_cargados = True
        st.success("✅ Datos cargados correctamente en Base de Datos.")

    except Exception as e:
        st.error(f"❌ Error crítico en la carga: {str(e)}")
    finally:
        if os.path.exists(temp_dir): shutil.rmtree(temp_dir)

def obtener_datos(categoria):
    """Consulta a BD y cálculo de áreas"""
    try:
        engine = get_engine()
        query = "SELECT * FROM andalucia_usos_suelo"
        params = {}
        
        if categoria:
            query += " WHERE fclass = %(cat)s"
            params = {'cat': categoria}
            
        # Leer de PostGIS
        gdf = gpd.read_postgis(query, engine, geom_col="geometry", params=params)
        
        if gdf.empty: return gdf

        # Cálculos (Hectáreas)
        gdf_utm = gdf.to_crs(epsg=25830) # Pasamos a metros
        gdf['area_ha'] = (gdf_utm.geometry.area / 10000).round(1)
        
        return gdf.to_crs(epsg=4326) # Volver a GPS para el mapa

    except Exception as e:
        st.error(f"Error de conexión a BD: {e}. ¿Está Docker corriendo en el puerto 5433?")
        return gpd.GeoDataFrame()

# --- INTERFAZ GRÁFICA ---

st.set_page_config(page_title="Andalucía Verde", layout="wide")

st.title("Andalucía Verde 🌳")
st.markdown("Proyecto de Bases de Datos Espaciales")

# 1. Panel de Control
col1, col2 = st.columns([1, 2])

with col1:
    st.subheader("Gestión")
    if st.button("📥 Cargar Datos (ETL)", type="primary"):
        cargar_datos_etl()
    
    st.divider()
    
    st.subheader("Filtros")
    opcion = st.radio(
        "Tipo de zona:",
        ["Todo", "Bosque", "Reserva Natural"]
    )
    
    # Mapeo para la BD
    mapa_cat = {"Todo": None, "Bosque": "forest", "Reserva Natural": "nature_reserve"}
    cat_seleccionada = mapa_cat[opcion]
    
    # Botón que activa el estado
    if st.button("🔍 Visualizar datos"):
        st.session_state.visualizar = True

with col2:
    # 2. Visualización
    if st.session_state.visualizar:
        df = obtener_datos(cat_seleccionada)
        
        if not df.empty:
            # Métricas
            total = df['area_ha'].sum()
            st.metric("Superficie Total", f"{total:,.1f} ha", delta=f"{len(df)} zonas")
            
            # Mapa
            centroid = df.unary_union.centroid
            m = folium.Map(location=[centroid.y, centroid.x], zoom_start=9)
            
            folium.GeoJson(
                df,
                tooltip=folium.GeoJsonTooltip(fields=["name", "area_ha"], aliases=["Nombre:", "Has:"]),
                style_function=lambda x: {
                    'fillColor': '#228B22' if x['properties']['fclass']=='forest' else '#7FFF00',
                    'color': 'black', 'weight': 0.5, 'fillOpacity': 0.6
                }
            ).add_to(m)
            
            st_folium(m, width="100%", height=600)
        else:
            st.warning("No hay datos que mostrar. Pulsa 'Cargar Datos' primero.")
    else:
        st.info("Selecciona un filtro y pulsa 'Visualizar datos' para ver el mapa.")