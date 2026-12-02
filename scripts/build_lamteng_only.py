import json
import os
import sys
from osgeo import gdal, ogr, osr

sys.stdout.reconfigure(line_buffering=True)
gdal.UseExceptions()
ogr.UseExceptions()

WORKSPACE = os.path.abspath(".")
SRC_GPKG = os.path.join(WORKSPACE, "data/processed/lampung_sawit_pks.gpkg")
SRC_RASTER = os.path.join(WORKSPACE, "data/processed/tutupan_sawit_lampung_utm48s.tif")

DST_GPKG = os.path.join(WORKSPACE, "data/processed/lampung_tengah_sawit_pks.gpkg")
DST_RASTER = os.path.join(WORKSPACE, "data/processed/tutupan_sawit_lamteng_utm48s.tif")
STATS_JSON = os.path.join(WORKSPACE, "data/processed/summary_lamteng.json")

if os.path.exists(DST_GPKG):
    os.remove(DST_GPKG)

utm48s = osr.SpatialReference()
utm48s.ImportFromEPSG(32748)
utm48s.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
wgs84 = osr.SpatialReference()
wgs84.ImportFromEPSG(4326)
wgs84.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
ct_to_wgs = osr.CoordinateTransformation(utm48s, wgs84)

src_ds = ogr.Open(SRC_GPKG, 0)
drv = ogr.GetDriverByName("GPKG")
dst_ds = drv.CreateDataSource(DST_GPKG)

def copy_layer(src_name, dst_name, where=None, clip_geom=None):
    s_lyr = src_ds.GetLayerByName(src_name)
    if where:
        s_lyr.SetAttributeFilter(where)
    if clip_geom is not None:
        s_lyr.SetSpatialFilter(clip_geom)
    gtype = s_lyr.GetGeomType()
    d_lyr = dst_ds.CreateLayer(dst_name, srs=utm48s, geom_type=gtype)
    s_defn = s_lyr.GetLayerDefn()
    for i in range(s_defn.GetFieldCount()):
        d_lyr.CreateField(s_defn.GetFieldDefn(i))
    d_defn = d_lyr.GetLayerDefn()

    s_lyr.ResetReading()
    dst_ds.StartTransaction()
    cnt = 0
    for f in s_lyr:
        g = f.GetGeometryRef()
        if g is None:
            continue
        gc = g.Clone()
        if clip_geom is not None:
            if not gc.Intersects(clip_geom):
                continue
            if not clip_geom.Contains(gc):
                gc = gc.Intersection(clip_geom)
                if gc is None or gc.IsEmpty():
                    continue
        nf = ogr.Feature(d_defn)
        nf.SetGeometry(gc)
        for i in range(s_defn.GetFieldCount()):
            nf.SetField(i, f.GetField(i))
        d_lyr.CreateFeature(nf)
        cnt += 1
    dst_ds.CommitTransaction()
    s_lyr.SetSpatialFilter(None)
    s_lyr.SetAttributeFilter(None)
    print(f"Layer {dst_name}: {cnt} features")
    return d_lyr

# 1. Batas Kabupaten Lampung Tengah
kab_lyr = copy_layer("batas_kabupaten", "batas_kabupaten", where="NAME_2 = 'Lampung Tengah'")
kab_lyr.ResetReading()
lt_feat = kab_lyr.GetNextFeature()
lt_geom = lt_feat.GetGeometryRef().Clone()
lt_feat = None

# 2. Batas Kecamatan Lampung Tengah
copy_layer("batas_kecamatan", "batas_kecamatan", where="NAME_2 = 'Lampung Tengah'")

# 3. Jaringan Jalan clipped strictly to Lampung Tengah
copy_layer("jaringan_jalan", "jaringan_jalan", clip_geom=lt_geom)

# 4. Area Layanan clipped strictly to Lampung Tengah
copy_layer("area_layanan_pks", "area_layanan_pks", clip_geom=lt_geom)

# 5. Sentra Kebun Rakyat & Rute for Lampung Tengah
copy_layer("sentra_kebun_rakyat", "sentra_kebun_rakyat", where="kabupaten = 'Lampung Tengah'")
copy_layer("rute_kebun_ke_pks", "rute_kebun_ke_pks", where="kabupaten = 'Lampung Tengah'")

# 6. Lokasi PKS: inside Lampung Tengah OR within 20 km of Lampung Tengah border
s_pks = src_ds.GetLayerByName("lokasi_pks")
d_pks = dst_ds.CreateLayer("lokasi_pks", srs=utm48s, geom_type=ogr.wkbPoint)
s_defn = s_pks.GetLayerDefn()
for i in range(s_defn.GetFieldCount()):
    d_pks.CreateField(s_defn.GetFieldDefn(i))
d_pks.CreateField(ogr.FieldDefn("dalam_lamteng", ogr.OFTInteger))

s_pks.ResetReading()
pks_list = []
for f in s_pks:
    g = f.GetGeometryRef()
    inside = 1 if lt_geom.Contains(g) else 0
    if not inside and g.Distance(lt_geom) > 20000:
        continue
    nf = ogr.Feature(d_pks.GetLayerDefn())
    nf.SetGeometry(g.Clone())
    for i in range(s_defn.GetFieldCount()):
        nf.SetField(i, f.GetField(i))
    nf.SetField("dalam_lamteng", inside)
    d_pks.CreateFeature(nf)
    lon, lat, _ = ct_to_wgs.TransformPoint(g.GetX(), g.GetY())
    pks_list.append({
        "mill_name": f.GetField("mill_name"),
        "company": f.GetField("company"),
        "group_name": f.GetField("group_name"),
        "kabupaten": f.GetField("kabupaten"),
        "capacity_tph": f.GetField("capacity_tph"),
        "kapasitas_kelas": f.GetField("kapasitas_kelas"),
        "dalam_lamteng": inside,
        "lon": round(lon, 5), "lat": round(lat, 5),
    })
print(f"Layer lokasi_pks: {len(pks_list)} total ({sum(m['dalam_lamteng'] for m in pks_list)} inside Lampung Tengah)")

# Collect kecamatan summary for Lampung Tengah
kec_lyr = dst_ds.GetLayerByName("batas_kecamatan")
kec_lyr.ResetReading()
kec_records = []
for kf in kec_lyr:
    kec_records.append({
        "kabupaten": "Lampung Tengah",
        "kecamatan": kf.GetField("NAME_3"),
        "luas_wilayah_ha": float(kf.GetField("luas_wilayah_ha") or 0.0),
        "sawit_rakyat_ha": float(kf.GetField("sawit_rakyat_ha") or 0.0),
        "sawit_industri_ha": float(kf.GetField("sawit_industri_ha") or 0.0),
        "kerapatan_jalan": float(kf.GetField("kerapatan_jalan") or 0.0),
        "jarak_pks_km": float(kf.GetField("jarak_pks_km") or 0.0),
        "waktu_menit": float(kf.GetField("waktu_menit") or 0.0),
        "pks_terdekat": str(kf.GetField("pks_terdekat") or "-"),
        "jml_pks_25km": int(kf.GetField("jml_pks_25km") or 0),
        "jml_pks_50km": int(kf.GetField("jml_pks_50km") or 0),
        "jml_pks_75km": int(kf.GetField("jml_pks_75km") or 0),
        "aksesibilitas": str(kf.GetField("aksesibilitas") or "Rendah"),
        "prioritas": str(kf.GetField("prioritas") or "Non-Sentra"),
    })

dst_ds = None
src_ds = None

# 7. Clip raster strictly to Lampung Tengah
print("Clipping Descals 2024 raster to Lampung Tengah...")
opt = gdal.WarpOptions(
    format="GTiff",
    dstSRS="EPSG:32748",
    xRes=10, yRes=10,
    resampleAlg="near",
    cutlineDSName=DST_GPKG,
    cutlineLayer="batas_kabupaten",
    cropToCutline=True,
    dstNodata=255,
    creationOptions=["COMPRESS=DEFLATE", "TILED=YES"],
)
rds = gdal.Warp(DST_RASTER, SRC_RASTER, options=opt)
rds = None
print("Clipped raster:", DST_RASTER, round(os.path.getsize(DST_RASTER) / 1e6, 2), "MB")

tot_rakyat = sum(r["sawit_rakyat_ha"] for r in kec_records)
tot_ind = sum(r["sawit_industri_ha"] for r in kec_records)
sentra = [r for r in kec_records if r["sawit_rakyat_ha"] > 0]
avg_d = sum(r["jarak_pks_km"] for r in sentra) / len(sentra) if sentra else 0.0
luas_50 = sum(r["sawit_rakyat_ha"] for r in kec_records if r["jarak_pks_km"] <= 50.0)
pct_50 = (100.0 * luas_50 / tot_rakyat) if tot_rakyat > 0 else 0.0

summary = {
    "wilayah": "Kabupaten Lampung Tengah",
    "crs": "EPSG:32748 (WGS 84 / UTM Zone 48S)",
    "total_sawit_rakyat_ha": round(tot_rakyat, 2),
    "total_sawit_industri_ha": round(tot_ind, 2),
    "jumlah_kecamatan": len(kec_records),
    "jumlah_pks_dalam": sum(m["dalam_lamteng"] for m in pks_list),
    "jumlah_pks_sekitar": len(pks_list),
    "rata_jarak_km": round(avg_d, 2),
    "pct_terjangkau_50km": round(pct_50, 1),
    "kecamatan": sorted(kec_records, key=lambda x: x["sawit_rakyat_ha"], reverse=True),
    "pks": pks_list,
}
with open(STATS_JSON, "w", encoding="utf-8") as f:
    json.dump(summary, f, indent=2, ensure_ascii=False)

print("Lampung Tengah GeoPackage & Stats DONE!")
print(f"  Sawit Rakyat: {tot_rakyat:,.1f} ha | Sawit Industri: {tot_ind:,.1f} ha | Kecamatan: {len(kec_records)} | PKS dalam Kab: {summary['jumlah_pks_dalam']} (+{len(pks_list)-summary['jumlah_pks_dalam']} perbatasan)")
