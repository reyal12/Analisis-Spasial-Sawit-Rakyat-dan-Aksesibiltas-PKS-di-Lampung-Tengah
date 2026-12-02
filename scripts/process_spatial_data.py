import json
import math
import os
import zipfile
import numpy as np
from osgeo import gdal, ogr, osr

gdal.UseExceptions()
ogr.UseExceptions()

WORKSPACE = os.path.abspath(".")
GPKG_PATH = os.path.join(WORKSPACE, "data/processed/lampung_sawit_pks.gpkg")
RASTER_OUT = os.path.join(WORKSPACE, "data/processed/tutupan_sawit_lampung_utm48s.tif")
STATS_JSON = os.path.join(WORKSPACE, "data/processed/summary_stats.json")

print("=== STEP 1: Mosaic & Clip Descals 2024 Raster ===")
hits = [
    "GlobalOilPalm_OP-extent_49200.tif",
    "GlobalOilPalm_OP-extent_49201.tif",
    "GlobalOilPalm_OP-extent_49202.tif",
    "GlobalOilPalm_OP-extent_49356.tif",
    "GlobalOilPalm_OP-extent_49357.tif",
    "GlobalOilPalm_OP-extent_49358.tif",
    "GlobalOilPalm_OP-extent_49512.tif",
    "GlobalOilPalm_OP-extent_49513.tif",
    "GlobalOilPalm_OP-extent_49514.tif",
]
zip_abs = os.path.abspath("data/raw/GlobalOilPalm_OP-extent.zip").replace("\\", "/")
vsis = [f"/vsizip/{zip_abs}/{h}" for h in hits]
vrt_path = os.path.join(WORKSPACE, "data/processed/descals_lampung.vrt")
vrt = gdal.BuildVRT(vrt_path, vsis)
vrt = None

if not os.path.exists(RASTER_OUT):
    opt = gdal.WarpOptions(
        format="GTiff",
        dstSRS="EPSG:32748",
        xRes=10,
        yRes=10,
        resampleAlg="near",
        cutlineDSName=GPKG_PATH,
        cutlineLayer="batas_provinsi",
        cropToCutline=True,
        dstNodata=255,
        creationOptions=["COMPRESS=DEFLATE", "TILED=YES", "BIGTIFF=IF_SAFER"],
    )
    ds = gdal.Warp(RASTER_OUT, vrt_path, options=opt)
    ds = None
print("Raster ready:", RASTER_OUT, round(os.path.getsize(RASTER_OUT) / 1e6, 2), "MB")

# Inspect raster unique values (sample or full)
rds = gdal.Open(RASTER_OUT)
rband = rds.GetRasterBand(1)
gt = rds.GetGeoTransform()
cols, rows = rds.RasterXSize, rds.RasterYSize
print(f"Raster size: {cols} x {rows}, pixel: {gt[1]} x {abs(gt[5])}")

# Count values block by block to avoid huge RAM
vals_count = {}
block_h = 2048
for y0 in range(0, rows, block_h):
    bh = min(block_h, rows - y0)
    arr = rband.ReadAsArray(0, y0, cols, bh)
    u, c = np.unique(arr, return_counts=True)
    for k, v in zip(u, c):
        vals_count[int(k)] = vals_count.get(int(k), 0) + int(v)
print("Raster pixel counts:", vals_count)
rds = None

print("\n=== STEP 2: Extract & Clean PKS Mills (Trase) ===")
with open("data/raw/IDN_PO_mills_clean.geojson", "r", encoding="utf-8") as f:
    trase = json.load(f)

wgs84 = osr.SpatialReference()
wgs84.ImportFromEPSG(4326)
wgs84.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
utm48s = osr.SpatialReference()
utm48s.ImportFromEPSG(32748)
utm48s.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
ct_to_utm = osr.CoordinateTransformation(wgs84, utm48s)

gpkg_ds = ogr.Open(GPKG_PATH, 1)
prov_lyr = gpkg_ds.GetLayerByName("batas_provinsi")
prov_geom = prov_lyr.GetNextFeature().GetGeometryRef().Clone()

# Create/replace lokasi_pks layer
if gpkg_ds.GetLayerByName("lokasi_pks"):
    gpkg_ds.DeleteLayer("lokasi_pks")
pks_lyr = gpkg_ds.CreateLayer("lokasi_pks", srs=utm48s, geom_type=ogr.wkbPoint)
for fname, ftype in [
    ("trase_code", ogr.OFTString),
    ("uml_id", ogr.OFTString),
    ("mill_name", ogr.OFTString),
    ("company", ogr.OFTString),
    ("group_name", ogr.OFTString),
    ("kabupaten", ogr.OFTString),
    ("province", ogr.OFTString),
    ("capacity_tph", ogr.OFTReal),
    ("kapasitas_kelas", ogr.OFTString),
    ("active", ogr.OFTString),
    ("dalam_lampung", ogr.OFTInteger),
]:
    pks_lyr.CreateField(ogr.FieldDefn(fname, ftype))

pks_list = []
for ft in trase.get("features", []):
    p = ft["properties"]
    lon, lat = ft["geometry"]["coordinates"]
    # Filter to Lampung or within ~25 km of Lampung (lon 103.3..106.2, lat -6.2..-3.5)
    if not (103.3 <= lon <= 106.2 and -6.2 <= lat <= -3.5):
        continue
    x, y, _ = ct_to_utm.TransformPoint(lon, lat)
    pt = ogr.Geometry(ogr.wkbPoint)
    pt.AddPoint(x, y)
    inside = 1 if (prov_geom.Contains(pt) or "lampung" in str(p.get("province_name", "")).lower()) else 0
    # Include Lampung mills + border mills within 25km
    if not inside and pt.Distance(prov_geom) > 25000:
        continue
    cap = p.get("capacity_tonnes_ffb_hour")
    cap_val = float(cap) if cap is not None else -1.0
    if cap_val < 0:
        cap_cls = "Tidak Diketahui"
    elif cap_val < 30:
        cap_cls = "Kecil (<30 ton/jam)"
    elif cap_val <= 60:
        cap_cls = "Sedang (30-60 ton/jam)"
    else:
        cap_cls = "Besar (>60 ton/jam)"

    feat = ogr.Feature(pks_lyr.GetLayerDefn())
    feat.SetGeometry(pt)
    feat.SetField("trase_code", str(p.get("trase_code") or ""))
    feat.SetField("uml_id", str(p.get("uml_id") or ""))
    feat.SetField("mill_name", str(p.get("mill_name") or ""))
    feat.SetField("company", str(p.get("company") or ""))
    feat.SetField("group_name", str(p.get("group") or ""))
    feat.SetField("kabupaten", str(p.get("kabupaten_name") or ""))
    feat.SetField("province", str(p.get("province_name") or ""))
    feat.SetField("capacity_tph", cap_val)
    feat.SetField("kapasitas_kelas", cap_cls)
    feat.SetField("active", str(p.get("active") or ""))
    feat.SetField("dalam_lampung", inside)
    pks_lyr.CreateFeature(feat)
    pks_list.append({
        "id": len(pks_list),
        "mill_name": str(p.get("mill_name") or ""),
        "company": str(p.get("company") or ""),
        "group_name": str(p.get("group") or ""),
        "capacity_tph": cap_val,
        "kapasitas_kelas": cap_cls,
        "dalam_lampung": inside,
        "x": x,
        "y": y,
        "lon": lon,
        "lat": lat,
    })

print(f"Saved {len(pks_list)} PKS mills ({sum(1 for m in pks_list if m['dalam_lampung']==1)} inside Lampung)")
gpkg_ds = None
