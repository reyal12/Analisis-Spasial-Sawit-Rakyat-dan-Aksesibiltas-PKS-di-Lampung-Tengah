import json
import os
from osgeo import ogr, osr

GPKG = "data/processed/lampung_tengah_sawit_pks.gpkg"
OUT_JS = "outputs/webgis/data_layers.js"

wgs84 = osr.SpatialReference()
wgs84.ImportFromEPSG(4326)
wgs84.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
utm48s = osr.SpatialReference()
utm48s.ImportFromEPSG(32748)
utm48s.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
ct = osr.CoordinateTransformation(utm48s, wgs84)

ds = ogr.Open(GPKG, 0)

def layer_to_geojson(layer_name, fields, simplify_m=80):
    lyr = ds.GetLayerByName(layer_name)
    lyr.ResetReading()
    features = []
    for f in lyr:
        g = f.GetGeometryRef()
        if g is None:
            continue
        gc = g.Clone()
        if simplify_m > 0 and gc.GetGeometryType() in (ogr.wkbPolygon, ogr.wkbMultiPolygon, ogr.wkbLineString, ogr.wkbMultiLineString):
            gc = gc.SimplifyPreserveTopology(simplify_m)
        gc.Transform(ct)
        props = {fld: f.GetField(fld) for fld in fields}
        features.append({
            "type": "Feature",
            "properties": props,
            "geometry": json.loads(gc.ExportToJson()),
        })
    return {"type": "FeatureCollection", "features": features}

kab_gj = layer_to_geojson("batas_kabupaten", ["NAME_2", "sawit_rakyat_ha", "sawit_industri_ha", "jumlah_pks", "rata_jarak_km", "pct_terjangkau_50km"], simplify_m=100)
kec_gj = layer_to_geojson("batas_kecamatan", ["NAME_2", "NAME_3", "sawit_rakyat_ha", "sawit_industri_ha", "kerapatan_jalan", "jarak_pks_km", "waktu_menit", "pks_terdekat", "jml_pks_25km", "jml_pks_50km", "jml_pks_75km", "aksesibilitas", "prioritas"], simplify_m=80)
pks_gj = layer_to_geojson("lokasi_pks", ["mill_name", "company", "group_name", "kabupaten", "capacity_tph", "kapasitas_kelas", "active", "dalam_lamteng"], simplify_m=0)
sa_gj = layer_to_geojson("area_layanan_pks", ["radius_km", "label"], simplify_m=150)
rute_gj = layer_to_geojson("rute_kebun_ke_pks", ["kabupaten", "kecamatan", "pks_terdekat", "sawit_rakyat_ha", "jarak_km", "waktu_menit", "aksesibilitas"], simplify_m=80)

with open("data/processed/summary_lamteng.json", "r", encoding="utf-8") as f:
    stats = json.load(f)

with open(OUT_JS, "w", encoding="utf-8") as f:
    f.write("window.WEBGIS_DATA = ")
    json.dump({
        "stats": stats,
        "kabupaten": kab_gj,
        "kecamatan": kec_gj,
        "pks": pks_gj,
        "service_area": sa_gj,
        "rute": rute_gj,
    }, f, ensure_ascii=False)
    f.write(";\n")

print("Exported Lampung Tengah WebGIS data bundle:", OUT_JS, round(os.path.getsize(OUT_JS) / 1e6, 2), "MB")
