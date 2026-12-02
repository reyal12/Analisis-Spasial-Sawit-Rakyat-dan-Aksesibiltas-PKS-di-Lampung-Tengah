import json
import os
import zipfile
from osgeo import gdal, osr, ogr

# 1. Inspect Trase mills in Lampung
with open("data/raw/IDN_PO_mills_clean.geojson", "r", encoding="utf-8") as f:
    trase = json.load(f)
feats = trase.get("features", [])
print("Total Trase IDN mills:", len(feats))
if feats:
    print("Sample props:", feats[0]["properties"])
lampung_trase = [
    ft for ft in feats
    if "lampung" in str(ft["properties"].get("province", "")).lower()
    or (103.5 <= ft["geometry"]["coordinates"][0] <= 106.1 and -6.2 <= ft["geometry"]["coordinates"][1] <= -3.7)
]
print("Lampung Trase mills:", len(lampung_trase))
for ft in lampung_trase[:5]:
    p = ft["properties"]
    print("  -", p.get("mill_name"), "|", p.get("kabupaten"), "| cap:", p.get("capacity"), "|", ft["geometry"]["coordinates"])

# 2. Find Descals tiles intersecting Lampung
z = zipfile.ZipFile("data/raw/GlobalOilPalm_OP-extent.zip")
tifs = [n for n in z.namelist() if n.endswith(".tif")]
print("Total Descals TIFs:", len(tifs))

# Lampung WGS84 bbox: 103.5..106.1, -6.2..-3.7
# Transform each tile bbox to WGS84
wgs84 = osr.SpatialReference()
wgs84.ImportFromEPSG(4326)
wgs84.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)

hits = []
zip_abs = os.path.abspath("data/raw/GlobalOilPalm_OP-extent.zip").replace("\\", "/")
for i, t in enumerate(tifs):
    vsi = f"/vsizip/{zip_abs}/{t}"
    ds = gdal.Open(vsi)
    if ds is None:
        continue
    gt = ds.GetGeoTransform()
    srs = osr.SpatialReference()
    srs.ImportFromWkt(ds.GetProjection())
    srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    ct = osr.CoordinateTransformation(srs, wgs84)
    x0, x1 = gt[0], gt[0] + gt[1] * ds.RasterXSize
    y0, y1 = gt[3], gt[3] + gt[5] * ds.RasterYSize
    lon0, lat0, _ = ct.TransformPoint(min(x0, x1), min(y0, y1))
    lon1, lat1, _ = ct.TransformPoint(max(x0, x1), max(y0, y1))
    if i == 0:
        print("Sample tile 0:", t, "WGS84:", (lon0, lat0, lon1, lat1))
    if lon1 >= 103.5 and lon0 <= 106.1 and lat1 >= -6.2 and lat0 <= -3.7:
        hits.append(t)

print("Lampung Descals hits:", len(hits), hits)
