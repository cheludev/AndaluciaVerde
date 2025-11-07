import streamlit as st
import geopandas as gp
import folium
from streamlit_folium import st_folium
from utils import db_utils as db

DATA_FILE = "./data/gis_osm_landuse_a_free_1.shp"

ff = gp.read_file(DATA_FILE)
df = ff[ ['fclass', 'name', 'geometry'] ]
df = ff[ df['fclass'] == 'forest' ]
rows = df.head(5)
print(rows)


st.title("Andalucía Verde")

option = st.selectbox(
    "Selecciona qué quieres ver",
    ("---", "Bosque", "Reserva natural"),
)
df = None
if option == "Bosque":
    df = db.load_folium_data("forest")
elif option == "Reserva natural":
    df = db.load_folium_data("nature_reserve")
else:
    df = db.load_folium_empty_data()

df['area_ha'] = df['area_m2'] / 10_000
df['area_ha'] = df['area_ha'].round(1)

filtered = df

if not filtered.empty:
    centroid = filtered.union_all().centroid

    m = folium.Map(location=[centroid.y, centroid.x], zoom_start=6)

    
    tooltip = folium.GeoJsonTooltip(
        fields=["name", "area_ha"],
        aliases=["Nombre", "Superficie (ha)"],
        localize=True,
        sticky=False
    )

    folium.GeoJson(filtered, tooltip=tooltip).add_to(m)

    st_folium(m, width=700, height=500)
else:
    st.info("Selecciona una categoría válida para visualizar el mapa.")
