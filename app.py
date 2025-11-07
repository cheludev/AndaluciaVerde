import streamlit as st
import geopandas as gp
import folium
from streamlit_folium import st_folium
import requests
import zipfile
import io
from sqlalchemy import create_engine, text
import geopandas as gp
import os

URL = "https://www.uhu.es/jluis.dominguez/AGI/andalucia-landuse.shp.zip"
ZIP_PATH = "data/andalucia.zip"
EXTRACT_DIR = "data/andalucia_shp"


############################
#       funciones
############################


def connect_database():
    engine = create_engine("postgresql://postgres:postgres@localhost:5432/nyc")
    connection = engine.connect()
    return engine

def load_folium_data(fc):
    
    engine = connect_database()
    query = "SELECT fclass, name, geometry FROM andalucia_usos_suelo WHERE fclass = %s"
    df = gp.read_postgis(query, engine, geom_col="geometry", params=(fc,))
        
    df = df.to_crs(epsg=25830)
    df['area_m2'] = df.geometry.area
    df = df.to_crs(epsg=4326)
    
    return df

def load_folium_empty_data():
    engine = connect_database()
    query = "SELECT fclass, name, geometry FROM andalucia_usos_suelo"
    df = gp.read_postgis(query, engine, geom_col="geometry")
    
    df = df.to_crs(epsg=25830)
    df['area_m2'] = df.geometry.area
    df = df.to_crs(epsg=4326)
    
    return df


def cargar_desde_url_y_subir():
    
    response = requests.get(URL, verify=False)
    response.raise_for_status()
    
    zip_bytes = io.BytesIO(response.content) #Cojo los bytes del zip (respuesta del content)
    with zipfile.ZipFile(zip_bytes) as z: #Lo "abro"
        
        shp_files = [f for f in z.namelist() if f.endswith(".shp")] #Archivos del zip que acabe en shp
        if not shp_files:
            raise Exception("No se encontró ningún archivo .shp en el ZIP")

        # Extraigo(extract) todos(all) los archivos a una carpeta temporal en memoria
        z.extractall("temp_shp")

        # Lo leo en el shapefile (Lo que leo es el primer nombre de la lista que contiene todos los archivos)
        gdf = gp.read_file(f"temp_shp/{shp_files[0]}")

        # Subir a la base de datos
        engine = connect_database()
        gdf.to_postgis("andalucia_usos_suelo", engine, if_exists="replace", index=False)
        return gdf
        
        
##############################################
#       STREAMLIT DESIGN
##############################################

        
st.title("Andalucía Verde")


if st.button("Cargar desde URL y subir a la base de datos"):
    with st.status("Cargando datos...", expanded=True) as status:
        try:
            gdf = cargar_desde_url_y_subir()
            status.update(label="Datos cargados y subidos a la base de datos.", state="complete")
            st.dataframe(gdf.head())
        except Exception as e:
            status.update(f"Error: {e}", state = "error")
            

option = st.selectbox("Selecciona qué quieres ver", ("---", "Bosque", "Reserva natural", "TODO"))
df = None
if option == "Bosque":
    df = load_folium_data("forest")
elif option == "Reserva natural":
    df = load_folium_data("nature_reserve")
else:
    df = load_folium_empty_data()

# Cálculo de superficie
df['area_ha'] = df['area_m2'] / 10_000
df['area_ha'] = df['area_ha'].round(1)

# Mostrar mapa
if not df.empty:
    centroid = df.union_all().centroid
    m = folium.Map(location=[centroid.y, centroid.x], zoom_start=6)
    tooltip = folium.GeoJsonTooltip(
        fields=["name", "area_ha"],
        aliases=["Nombre", "Superficie (ha)"],
        localize=True,
        sticky=False
    )
    folium.GeoJson(df, tooltip=tooltip).add_to(m)
    st_folium(m, width=700, height=500)
else:
    st.info("Selecciona una categoría válida para visualizar el mapa.")
