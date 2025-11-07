from sqlalchemy import create_engine, text
from utils import db_utils as db
import geopandas as gp


def connect_database():
    engine = create_engine("postgresql://postgres:postgres@localhost:5432/nyc")
    connection = engine.connect()
    return engine

def load_folium_data(fc):
    engine = db.connect_database()
    query = "SELECT fclass, name, geometry FROM andalucia_usos_suelo WHERE fclass = %s"
    df = gp.read_postgis(query, engine, geom_col="geometry", params=(fc,))
        
    df = df.to_crs(epsg=25830)
    df['area_m2'] = df.geometry.area
    df = df.to_crs(epsg=4326)
    
    return df

def load_folium_empty_data():
    engine = db.connect_database()
    query = "SELECT fclass, name, geometry FROM andalucia_usos_suelo"
    df = gp.read_postgis(query, engine, geom_col="geometry")
    
    df = df.to_crs(epsg=25830)
    df['area_m2'] = df.geometry.area
    df = df.to_crs(epsg=4326)
    
    return df
