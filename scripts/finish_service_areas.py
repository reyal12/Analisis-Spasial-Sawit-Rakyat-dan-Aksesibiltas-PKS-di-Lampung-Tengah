import json
import os
from collections import defaultdict
import numpy as np
from osgeo import gdal, ogr, osr
from shapely.geometry import MultiPoint
from shapely.ops import unary_union
import shapely.wkb as shp_wkb

gdal.UseExceptions()
ogr.UseExceptions()

WORKSPACE = os.path.abspath(".")
GPKG_PATH = os.path.join(WORKSPACE, "data/processed/lampung_sawit_pks.gpkg")
STATS_JSON = os.path.join(WORKSPACE, "data/processed/summary_stats.json")

wgs84 = osr.SpatialReference()
wgs84.ImportFromEPSG(4326)
wgs84.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
utm48s = osr.SpatialReference()
utm48s.ImportFromEPSG(32748)
utm48s.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
ct_to_wgs = osr.CoordinateTransformation(utm48s, wgs84)

gpkg_ds = ogr.Open(GPKG_PATH, 1)

# 1. Read kecamatan metrics already computed
kec_lyr = gpkg_ds.GetLayerByName("batas_kecamatan")
kec_records = []
kab_stats = defaultdict(lambda: {
    "sawit_rakyat_ha": 0.0, "sawit_industri_ha": 0.0,
    "jml_kec": 0, "sum_jarak": 0.0, "sentra_kec": 0,
    "rakyat_25km": 0.0, "rakyat_50km": 0.0, "rakyat_tinggi": 0.0,
    "rakyat_sedang": 0.0, "rakyat_rendah": 0.0
})

kec_lyr.ResetReading()
for kf in kec_lyr:
    k = kf.GetField("NAME_2")
    kec = kf.GetField("NAME_3")
    r_ha = float(kf.GetField("sawit_rakyat_ha") or 0.0)
    i_ha = float(kf.GetField("sawit_industri_ha") or 0.0)
    d_km = float(kf.GetField("jarak_pks_km") or 0.0)
    t_min = float(kf.GetField("waktu_menit") or 0.0)
    aks = str(kf.GetField("aksesibilitas") or "Rendah")
    c = kf.GetGeometryRef().Centroid()
    lon_c, lat_c, _ = ct_to_wgs.TransformPoint(c.GetX(), c.GetY())

    kec_records.append({
        "kabupaten": k,
        "kecamatan": kec,
        "luas_wilayah_ha": float(kf.GetField("luas_wilayah_ha") or 0.0),
        "sawit_rakyat_ha": r_ha,
        "sawit_industri_ha": i_ha,
        "kerapatan_jalan": float(kf.GetField("kerapatan_jalan") or 0.0),
        "jarak_pks_km": d_km,
        "waktu_menit": t_min,
        "pks_terdekat": str(kf.GetField("pks_terdekat") or "-"),
        "jml_pks_25km": int(kf.GetField("jml_pks_25km") or 0),
        "jml_pks_50km": int(kf.GetField("jml_pks_50km") or 0),
        "jml_pks_75km": int(kf.GetField("jml_pks_75km") or 0),
        "aksesibilitas": aks,
        "prioritas": str(kf.GetField("prioritas") or "Non-Sentra"),
        "lon": round(lon_c, 5),
        "lat": round(lat_c, 5),
    })

    ks = kab_stats[k]
    ks["sawit_rakyat_ha"] += r_ha
    ks["sawit_industri_ha"] += i_ha
    ks["jml_kec"] += 1
    if r_ha > 0:
        ks["sum_jarak"] += d_km
        ks["sentra_kec"] += 1
    if d_km <= 25.0:
        ks["rakyat_25km"] += r_ha
    if d_km <= 50.0:
        ks["rakyat_50km"] += r_ha
    if aks == "Tinggi":
        ks["rakyat_tinggi"] += r_ha
    elif aks == "Sedang":
        ks["rakyat_sedang"] += r_ha
    else:
        ks["rakyat_rendah"] += r_ha

# 2. Read PKS mills
pks_lyr = gpkg_ds.GetLayerByName("lokasi_pks")
pks_list = []
pks_lyr.ResetReading()
for pf in pks_lyr:
    g = pf.GetGeometryRef()
    lon, lat, _ = ct_to_wgs.TransformPoint(g.GetX(), g.GetY())
    pks_list.append({
        "mill_name": pf.GetField("mill_name"),
        "company": pf.GetField("company"),
        "group_name": pf.GetField("group_name"),
        "kabupaten": pf.GetField("kabupaten"),
        "capacity_tph": pf.GetField("capacity_tph"),
        "kapasitas_kelas": pf.GetField("kapasitas_kelas"),
        "dalam_lampung": pf.GetField("dalam_lampung"),
        "x": g.GetX(), "y": g.GetY(),
        "lon": round(lon, 5), "lat": round(lat, 5),
    })

# 3. Update batas_kabupaten
kab_lyr = gpkg_ds.GetLayerByName("batas_kabupaten")
kab_defn = kab_lyr.GetLayerDefn()
for fname, ftype in [
    ("sawit_rakyat_ha", ogr.OFTReal),
    ("sawit_industri_ha", ogr.OFTReal),
    ("total_sawit_ha", ogr.OFTReal),
    ("jumlah_pks", ogr.OFTInteger),
    ("rata_jarak_km", ogr.OFTReal),
    ("pct_terjangkau_50km", ogr.OFTReal),
    ("produktivitas_est_tph", ogr.OFTReal),
]:
    if kab_defn.GetFieldIndex(fname) == -1:
        kab_lyr.CreateField(ogr.FieldDefn(fname, ftype))

kab_lyr.ResetReading()
gpkg_ds.StartTransaction()
kab_summary = []
for kf in kab_lyr:
    kname = kf.GetField("NAME_2")
    kg = kf.GetGeometryRef()
    pks_cnt = 0
    for m in pks_list:
        if m["dalam_lampung"] == 1:
            pt = ogr.Geometry(ogr.wkbPoint)
            pt.AddPoint_2D(m["x"], m["y"])
            if kg.Contains(pt):
                pks_cnt += 1
    ks = kab_stats[kname]
    r_ha = round(ks["sawit_rakyat_ha"], 2)
    i_ha = round(ks["sawit_industri_ha"], 2)
    avg_d = round(ks["sum_jarak"] / ks["sentra_kec"], 2) if ks["sentra_kec"] > 0 else 0.0
    pct50 = round(100.0 * ks["rakyat_50km"] / r_ha, 1) if r_ha > 0 else 0.0

    kf.SetField("sawit_rakyat_ha", r_ha)
    kf.SetField("sawit_industri_ha", i_ha)
    kf.SetField("total_sawit_ha", round(r_ha + i_ha, 2))
    kf.SetField("jumlah_pks", pks_cnt)
    kf.SetField("rata_jarak_km", avg_d)
    kf.SetField("pct_terjangkau_50km", pct50)
    kf.SetField("produktivitas_est_tph", 15.0)
    kab_lyr.SetFeature(kf)

    kab_summary.append({
        "kabupaten": kname,
        "sawit_rakyat_ha": r_ha,
        "sawit_industri_ha": i_ha,
        "jumlah_pks": pks_cnt,
        "rata_jarak_km": avg_d,
        "pct_terjangkau_50km": pct50,
        "rakyat_tinggi": round(ks["rakyat_tinggi"], 2),
        "rakyat_sedang": round(ks["rakyat_sedang"], 2),
        "rakyat_rendah": round(ks["rakyat_rendah"], 2),
    })
gpkg_ds.CommitTransaction()

# 4. Build Service Area Polygons from road network zones (1500m grid subsample)
prov_lyr = gpkg_ds.GetLayerByName("batas_provinsi")
prov_lyr.ResetReading()
prov_feat = prov_lyr.GetNextFeature()
prov_shp = shp_wkb.loads(bytes(prov_feat.GetGeometryRef().ExportToWkb()))
prov_feat = None
prov_lyr = None

road_lyr = gpkg_ds.GetLayerByName("jaringan_jalan")
cells_25, cells_50, cells_75 = {}, {}, {}
road_lyr.ResetReading()
for rf in road_lyr:
    d_km = rf.GetField("jarak_pks_km")
    if d_km is None or d_km < 0 or d_km > 75.0:
        continue
    g = rf.GetGeometryRef()
    if g is None:
        continue
    pt = g.Centroid()
    x, y = pt.GetX(), pt.GetY()
    cell = (int(x // 1500), int(y // 1500))
    if d_km <= 25.0:
        cells_25[cell] = (x, y)
    if d_km <= 50.0:
        cells_50[cell] = (x, y)
    if d_km <= 75.0:
        cells_75[cell] = (x, y)

road_lyr = None
kec_lyr = None
pks_lyr = None
kab_lyr = None
gpkg_ds = None
gpkg_ds = ogr.Open(GPKG_PATH, 1)

if gpkg_ds.GetLayerByName("area_layanan_pks"):
    gpkg_ds.DeleteLayer("area_layanan_pks")
sa_lyr = gpkg_ds.CreateLayer("area_layanan_pks", srs=utm48s, geom_type=ogr.wkbMultiPolygon)
sa_lyr.CreateField(ogr.FieldDefn("radius_km", ogr.OFTInteger))
sa_lyr.CreateField(ogr.FieldDefn("label", ogr.OFTString))

for rad_km, pts_dict, lbl in [
    (75, cells_75, "Area Layanan <= 75 km"),
    (50, cells_50, "Area Layanan <= 50 km"),
    (25, cells_25, "Area Layanan <= 25 km"),
]:
    pts = list(pts_dict.values())
    if not pts:
        continue
    # Chunked buffer union to stay fast & low memory
    chunks = [MultiPoint(pts[i:i+500]).buffer(2200, quad_segs=2) for i in range(0, len(pts), 500)]
    merged = unary_union(chunks).intersection(prov_shp)
    geom = ogr.CreateGeometryFromWkb(shp_wkb.dumps(merged))
    if geom.GetGeometryType() == ogr.wkbPolygon:
        mp = ogr.Geometry(ogr.wkbMultiPolygon)
        mp.AddGeometry(geom)
        geom = mp
    sf = ogr.Feature(sa_lyr.GetLayerDefn())
    sf.SetGeometry(geom)
    sf.SetField("radius_km", rad_km)
    sf.SetField("label", lbl)
    sa_lyr.CreateFeature(sf)
    print(f"Service area {lbl}: {len(pts)} cells")

gpkg_ds = None

total_rakyat = sum(k["sawit_rakyat_ha"] for k in kab_summary)
total_industri = sum(k["sawit_industri_ha"] for k in kab_summary)
summary = {
    "provinsi": "Lampung",
    "crs": "EPSG:32748 (WGS 84 / UTM Zone 48S)",
    "total_sawit_rakyat_ha": round(total_rakyat, 2),
    "total_sawit_industri_ha": round(total_industri, 2),
    "jumlah_pks_lampung": sum(1 for m in pks_list if m["dalam_lampung"] == 1),
    "jumlah_pks_analisis": len(pks_list),
    "kabupaten": sorted(kab_summary, key=lambda x: x["sawit_rakyat_ha"], reverse=True),
    "kecamatan": sorted(kec_records, key=lambda x: x["sawit_rakyat_ha"], reverse=True),
    "pks": pks_list,
}
with open(STATS_JSON, "w", encoding="utf-8") as f:
    json.dump(summary, f, indent=2, ensure_ascii=False)

print("Kabupaten summary & Service Areas DONE!")
for k in summary["kabupaten"][:6]:
    print(f"  {k['kabupaten']}: Rakyat={k['sawit_rakyat_ha']:,.1f} ha | PKS={k['jumlah_pks']} | AvgJarak={k['rata_jarak_km']} km | Terjangkau50km={k['pct_terjangkau_50km']}%")
