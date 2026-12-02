import heapq
import json
import math
import os
import sys
import time
from collections import defaultdict
import numpy as np
from osgeo import gdal, ogr, osr

sys.stdout.reconfigure(line_buffering=True)
sys.stderr.reconfigure(line_buffering=True)

gdal.UseExceptions()
ogr.UseExceptions()

t0 = time.time()
WORKSPACE = os.path.abspath(".")
GPKG_PATH = os.path.join(WORKSPACE, "data/processed/lampung_sawit_pks.gpkg")
RASTER_PATH = os.path.join(WORKSPACE, "data/processed/tutupan_sawit_lampung_utm48s.tif")
STATS_JSON = os.path.join(WORKSPACE, "data/processed/summary_stats.json")

wgs84 = osr.SpatialReference()
wgs84.ImportFromEPSG(4326)
wgs84.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
utm48s = osr.SpatialReference()
utm48s.ImportFromEPSG(32748)
utm48s.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
ct_to_utm = osr.CoordinateTransformation(wgs84, utm48s)
ct_to_wgs = osr.CoordinateTransformation(utm48s, wgs84)

gpkg_ds = ogr.Open(GPKG_PATH, 1)

# ---------------------------------------------------------
# 1. EXTRACT & CLEAN PKS MILLS
# ---------------------------------------------------------
print("=== 1. Extracting PKS Mills ===")
prov_lyr = gpkg_ds.GetLayerByName("batas_provinsi")
prov_lyr.ResetReading()
prov_feat = prov_lyr.GetNextFeature()
prov_geom = prov_feat.GetGeometryRef().Clone()
prov_feat = None
prov_lyr = None
gpkg_ds = None
gpkg_ds = ogr.Open(GPKG_PATH, 1)

with open("data/raw/IDN_PO_mills_clean.geojson", "r", encoding="utf-8") as f:
    trase = json.load(f)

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
    if not (103.2 <= lon <= 106.3 and -6.2 <= lat <= -3.4):
        continue
    x, y, _ = ct_to_utm.TransformPoint(lon, lat)
    pt = ogr.Geometry(ogr.wkbPoint)
    pt.AddPoint(x, y)
    inside = 1 if (prov_geom.Contains(pt) or "lampung" in str(p.get("province_name", "")).lower()) else 0
    if not inside and pt.Distance(prov_geom) > 30000:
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
        "kabupaten": str(p.get("kabupaten_name") or ""),
        "capacity_tph": cap_val,
        "kapasitas_kelas": cap_cls,
        "dalam_lampung": inside,
        "x": x, "y": y, "lon": lon, "lat": lat,
    })

print(f"PKS extracted: {len(pks_list)} total ({sum(1 for m in pks_list if m['dalam_lampung']==1)} inside Lampung)")

# ---------------------------------------------------------
# 2. ZONAL STATS PER KECAMATAN (SMALLHOLDER & INDUSTRIAL)
# ---------------------------------------------------------
print("\n=== 2. Zonal Statistics (Descals 2024 x Kecamatan) ===")
rds = gdal.Open(RASTER_PATH)
gt = rds.GetGeoTransform()
cols, rows = rds.RasterXSize, rds.RasterYSize

kec_lyr = gpkg_ds.GetLayerByName("batas_kecamatan")
kec_lyr.ResetReading()
kec_meta = {}
for f in kec_lyr:
    fid = f.GetFID()
    g = f.GetGeometryRef()
    c = g.Centroid()
    kec_meta[fid] = {
        "fid": fid,
        "kabupaten": f.GetField("NAME_2"),
        "kecamatan": f.GetField("NAME_3"),
        "area_ha": g.GetArea() / 10000.0,
        "geom_cx": c.GetX(),
        "geom_cy": c.GetY(),
        "rakyat_px": 0,
        "industri_px": 0,
        "sum_x": 0.0,
        "sum_y": 0.0,
    }

# Rasterize each kecamatan within its own bounding box (uses < 10 MB RAM!)
rband = rds.GetRasterBand(1)
mem_drv = gdal.GetDriverByName("MEM")
ogr_mem_drv = ogr.GetDriverByName("Memory")

kec_lyr.ResetReading()
for kf in kec_lyr:
    fid = kf.GetFID()
    geom = kf.GetGeometryRef()
    minx, maxx, miny, maxy = geom.GetEnvelope()
    px0 = max(0, int(math.floor((minx - gt[0]) / gt[1])))
    px1 = min(cols, int(math.ceil((maxx - gt[0]) / gt[1])))
    py0 = max(0, int(math.floor((maxy - gt[3]) / gt[5])))
    py1 = min(rows, int(math.ceil((miny - gt[3]) / gt[5])))
    w, h = px1 - px0, py1 - py0
    if w <= 0 or h <= 0:
        continue

    # Create tiny in-memory vector & raster for this kecamatan
    mds = ogr_mem_drv.CreateDataSource("mem")
    mlyr = mds.CreateLayer("k", srs=utm48s, geom_type=ogr.wkbMultiPolygon)
    mf = ogr.Feature(mlyr.GetLayerDefn())
    mf.SetGeometry(geom)
    mlyr.CreateFeature(mf)

    kds = mem_drv.Create("", w, h, 1, gdal.GDT_Byte)
    kds.SetGeoTransform((gt[0] + px0 * gt[1], gt[1], 0.0, gt[3] + py0 * gt[5], 0.0, gt[5]))
    kds.SetProjection(rds.GetProjection())
    kband = kds.GetRasterBand(1)
    kband.Fill(0)
    gdal.RasterizeLayer(kds, [1], mlyr, burn_values=[1])
    k_arr = kband.ReadAsArray()
    r_arr = rband.ReadAsArray(px0, py0, w, h)

    mask2 = (r_arr == 2) & (k_arr == 1)
    if np.any(mask2):
        ys, xs = np.nonzero(mask2)
        kec_meta[fid]["rakyat_px"] = int(len(xs))
        ux = gt[0] + (px0 + xs + 0.5) * gt[1]
        uy = gt[3] + (py0 + ys + 0.5) * gt[5]
        kec_meta[fid]["sum_x"] = float(ux.sum())
        kec_meta[fid]["sum_y"] = float(uy.sum())

    mask1 = (r_arr == 1) & (k_arr == 1)
    if np.any(mask1):
        kec_meta[fid]["industri_px"] = int(np.count_nonzero(mask1))

    kds = None
    mds = None

rds = None

total_rakyat_ha = sum(m["rakyat_px"] * 0.01 for m in kec_meta.values())
total_industri_ha = sum(m["industri_px"] * 0.01 for m in kec_meta.values())
print(f"Zonal stats done: Sawit Rakyat = {total_rakyat_ha:,.1f} ha, Sawit Industri = {total_industri_ha:,.1f} ha")

# ---------------------------------------------------------
# 3. ROAD NETWORK GRAPH & SPEED ASSIGNMENT
# ---------------------------------------------------------
print("\n=== 3. Building Road Network Graph ===")
SPEED_MAP = {
    "motorway": 60.0, "motorway_link": 50.0,
    "trunk": 45.0, "trunk_link": 40.0,
    "primary": 45.0, "primary_link": 40.0,
    "secondary": 35.0, "secondary_link": 30.0,
    "tertiary": 25.0, "tertiary_link": 25.0,
    "residential": 20.0, "unclassified": 20.0,
    "service": 18.0, "living_street": 15.0,
    "track": 15.0, "track_grade1": 18.0, "track_grade2": 15.0,
    "track_grade3": 15.0, "track_grade4": 12.0, "track_grade5": 10.0,
    "path": 10.0, "footway": 10.0, "bridleway": 10.0,
}

road_lyr = gpkg_ds.GetLayerByName("jaringan_jalan")
road_defn = road_lyr.GetLayerDefn()
if road_defn.GetFieldIndex("kecepatan_kmh") == -1:
    road_lyr.CreateField(ogr.FieldDefn("kecepatan_kmh", ogr.OFTReal))
if road_defn.GetFieldIndex("panjang_m") == -1:
    road_lyr.CreateField(ogr.FieldDefn("panjang_m", ogr.OFTReal))
if road_defn.GetFieldIndex("waktu_menit") == -1:
    road_lyr.CreateField(ogr.FieldDefn("waktu_menit", ogr.OFTReal))
if road_defn.GetFieldIndex("jarak_pks_km") == -1:
    road_lyr.CreateField(ogr.FieldDefn("jarak_pks_km", ogr.OFTReal))
if road_defn.GetFieldIndex("zona_layanan") == -1:
    road_lyr.CreateField(ogr.FieldDefn("zona_layanan", ogr.OFTString))

# Snap nodes at 10m grid to clean topological disconnects
def snap_key(x, y):
    return (round(x / 10.0) * 10, round(y / 10.0) * 10)

node_id_map = {}
node_coords = []
adj = defaultdict(list)  # u -> list of (v, dist_m, time_min)
road_edges_meta = []     # (fid, u, v, length_m)

def get_node(x, y):
    k = snap_key(x, y)
    nid = node_id_map.get(k)
    if nid is None:
        nid = len(node_coords)
        node_id_map[k] = nid
        node_coords.append((float(x), float(y)))
    return nid

# Also track road length per kecamatan using spatial join? Fast way: midpoint in kecamatan!
# Let's build a fast spatial grid for kecamatan polygons or use OGR spatial filter later.
road_lyr.ResetReading()
gpkg_ds.StartTransaction()
count_roads = 0
for rf in road_lyr:
    fclass = str(rf.GetField("fclass") or "unclassified")
    spd = SPEED_MAP.get(fclass, 20.0)
    geom = rf.GetGeometryRef()
    if geom is None:
        continue
    length_m = geom.Length()
    tmin = (length_m / 1000.0) / spd * 60.0
    rf.SetField("kecepatan_kmh", spd)
    rf.SetField("panjang_m", round(length_m, 2))
    rf.SetField("waktu_menit", round(tmin, 3))
    road_lyr.SetFeature(rf)

    # Extract line segments for graph
    lines = [geom] if geom.GetGeometryType() in (ogr.wkbLineString, ogr.wkbLineString25D) else [geom.GetGeometryRef(i) for i in range(geom.GetGeometryCount())]
    first_u, last_v = None, None
    for ln in lines:
        npts = ln.GetPointCount()
        if npts < 2:
            continue
        pts = [ln.GetPoint(i) for i in range(npts)]
        # Add vertices at start, end, and every ~250m or intermediate vertices so intersections connect!
        prev_n = get_node(pts[0][0], pts[0][1])
        if first_u is None:
            first_u = prev_n
        for i in range(1, npts):
            dx = pts[i][0] - pts[i - 1][0]
            dy = pts[i][1] - pts[i - 1][1]
            seg_m = math.hypot(dx, dy)
            if seg_m < 0.1:
                continue
            cur_n = get_node(pts[i][0], pts[i][1])
            seg_t = (seg_m / 1000.0) / spd * 60.0
            if cur_n != prev_n:
                adj[prev_n].append((cur_n, seg_m, seg_t))
                adj[cur_n].append((prev_n, seg_m, seg_t))
            prev_n = cur_n
        last_v = prev_n
    if first_u is not None:
        road_edges_meta.append((rf.GetFID(), first_u, last_v))
    count_roads += 1
gpkg_ds.CommitTransaction()
print(f"Road graph built: {count_roads} features, {len(node_coords)} nodes")

# Keep only largest connected component or use spatial KDTree to snap to main component
from scipy.spatial import cKDTree

# Find connected components to ensure we snap PKS & centroids to reachable road nodes
visited = np.zeros(len(node_coords), dtype=bool)
comp_id = np.full(len(node_coords), -1, dtype=int)
comp_sizes = []
for start in range(len(node_coords)):
    if visited[start] or start not in adj:
        continue
    cid = len(comp_sizes)
    stack = [start]
    visited[start] = True
    cnt = 0
    while stack:
        u = stack.pop()
        comp_id[u] = cid
        cnt += 1
        for v, _, _ in adj[u]:
            if not visited[v]:
                visited[v] = True
                stack.append(v)
    comp_sizes.append(cnt)

main_cid = int(np.argmax(comp_sizes))
main_nodes = np.where(comp_id == main_cid)[0]
main_coords = np.array([node_coords[i] for i in main_nodes])
kdtree = cKDTree(main_coords)
print(f"Main connected road component: {len(main_nodes)} / {len(node_coords)} nodes ({100*len(main_nodes)/len(node_coords):.1f}%)")

# Snap PKS to main road component
for m in pks_list:
    dist_snap, idx = kdtree.query([m["x"], m["y"]])
    m["node"] = int(main_nodes[idx])
    m["snap_m"] = float(dist_snap)

# ---------------------------------------------------------
# 4. MULTI-SOURCE DIJKSTRA (NEAREST PKS & SERVICE AREA)
# ---------------------------------------------------------
print("\n=== 4. Running Network Analysis (Dijkstra) ===")
INF = 1e15
dist_arr = np.full(len(node_coords), INF)
time_arr = np.full(len(node_coords), INF)
nearest_pks = np.full(len(node_coords), -1, dtype=int)
parent_node = np.full(len(node_coords), -1, dtype=int)

pq = []
for m in pks_list:
    n = m["node"]
    if m["snap_m"] < dist_arr[n]:
        dist_arr[n] = m["snap_m"]
        time_arr[n] = (m["snap_m"] / 1000.0) / 20.0 * 60.0
        nearest_pks[n] = m["id"]
        heapq.heappush(pq, (dist_arr[n], n))

while pq:
    d, u = heapq.heappop(pq)
    if d > dist_arr[u]:
        continue
    for v, w_m, w_t in adj[u]:
        nd = d + w_m
        if nd < dist_arr[v]:
            dist_arr[v] = nd
            time_arr[v] = time_arr[u] + w_t
            nearest_pks[v] = nearest_pks[u]
            parent_node[v] = u
            heapq.heappush(pq, (nd, v))

# Count PKS within 25km, 50km, 75km for each node
pks_count_25 = np.zeros(len(node_coords), dtype=int)
pks_count_50 = np.zeros(len(node_coords), dtype=int)
pks_count_75 = np.zeros(len(node_coords), dtype=int)

for m in pks_list:
    d_local = {}
    start_n = m["node"]
    d_local[start_n] = m["snap_m"]
    hp = [(m["snap_m"], start_n)]
    while hp:
        d, u = heapq.heappop(hp)
        if d > d_local.get(u, INF) or d > 75000.0:
            continue
        for v, w_m, _ in adj[u]:
            nd = d + w_m
            if nd <= 75000.0 and nd < d_local.get(v, INF):
                d_local[v] = nd
                heapq.heappush(hp, (nd, v))
    for u, d in d_local.items():
        if d <= 25000.0:
            pks_count_25[u] += 1
        if d <= 50000.0:
            pks_count_50[u] += 1
        if d <= 75000.0:
            pks_count_75[u] += 1

# Update road layer with service area zone
print("Updating road network service area classes...")
road_lyr.ResetReading()
gpkg_ds.StartTransaction()
for fid, u, v in road_edges_meta:
    d_km = min(dist_arr[u], dist_arr[v]) / 1000.0
    if d_km >= 1e6:
        z = "Tidak Terjangkau"
        d_km = -1.0
    elif d_km <= 25.0:
        z = "0 - 25 km"
    elif d_km <= 50.0:
        z = "25 - 50 km"
    elif d_km <= 75.0:
        z = "50 - 75 km"
    else:
        z = "> 75 km"
    rf = road_lyr.GetFeature(fid)
    rf.SetField("jarak_pks_km", round(d_km, 2))
    rf.SetField("zona_layanan", z)
    road_lyr.SetFeature(rf)
gpkg_ds.CommitTransaction()

# ---------------------------------------------------------
# 5. KECAMATAN RESULTS, CENTROIDS, ROUTES, & SERVICE AREA POLYGONS
# ---------------------------------------------------------
print("\n=== 5. Computing Kecamatan Metrics, Routes & Service Areas ===")

# Road density per kecamatan via spatial filter
road_len_by_kec = defaultdict(float)
kec_lyr.ResetReading()
for kf in kec_lyr:
    fid = kf.GetFID()
    kg = kf.GetGeometryRef()
    road_lyr.SetSpatialFilter(kg)
    tot_m = 0.0
    for rf in road_lyr:
        tot_m += (rf.GetField("panjang_m") or 0.0)
    road_len_by_kec[fid] = tot_m / 1000.0  # km
road_lyr.SetSpatialFilter(None)

# Add new fields to batas_kecamatan
kec_defn = kec_lyr.GetLayerDefn()
new_kec_fields = [
    ("luas_wilayah_ha", ogr.OFTReal),
    ("sawit_rakyat_ha", ogr.OFTReal),
    ("sawit_industri_ha", ogr.OFTReal),
    ("total_sawit_ha", ogr.OFTReal),
    ("kerapatan_jalan", ogr.OFTReal),
    ("jarak_pks_km", ogr.OFTReal),
    ("waktu_menit", ogr.OFTReal),
    ("pks_terdekat", ogr.OFTString),
    ("jml_pks_25km", ogr.OFTInteger),
    ("jml_pks_50km", ogr.OFTInteger),
    ("jml_pks_75km", ogr.OFTInteger),
    ("aksesibilitas", ogr.OFTString),
    ("prioritas", ogr.OFTString),
]
for fname, ftype in new_kec_fields:
    if kec_defn.GetFieldIndex(fname) == -1:
        kec_lyr.CreateField(ogr.FieldDefn(fname, ftype))

# Create sentra_kebun_rakyat (centroids) and rute_kebun_ke_pks (shortest paths)
if gpkg_ds.GetLayerByName("sentra_kebun_rakyat"):
    gpkg_ds.DeleteLayer("sentra_kebun_rakyat")
cent_lyr = gpkg_ds.CreateLayer("sentra_kebun_rakyat", srs=utm48s, geom_type=ogr.wkbPoint)
for fname, ftype in [
    ("kabupaten", ogr.OFTString),
    ("kecamatan", ogr.OFTString),
    ("sawit_rakyat_ha", ogr.OFTReal),
    ("jarak_pks_km", ogr.OFTReal),
    ("waktu_menit", ogr.OFTReal),
    ("pks_terdekat", ogr.OFTString),
    ("jml_pks_50km", ogr.OFTInteger),
    ("aksesibilitas", ogr.OFTString),
    ("prioritas", ogr.OFTString),
]:
    cent_lyr.CreateField(ogr.FieldDefn(fname, ftype))

if gpkg_ds.GetLayerByName("rute_kebun_ke_pks"):
    gpkg_ds.DeleteLayer("rute_kebun_ke_pks")
route_lyr = gpkg_ds.CreateLayer("rute_kebun_ke_pks", srs=utm48s, geom_type=ogr.wkbLineString)
for fname, ftype in [
    ("kabupaten", ogr.OFTString),
    ("kecamatan", ogr.OFTString),
    ("pks_terdekat", ogr.OFTString),
    ("sawit_rakyat_ha", ogr.OFTReal),
    ("jarak_km", ogr.OFTReal),
    ("waktu_menit", ogr.OFTReal),
    ("aksesibilitas", ogr.OFTString),
]:
    route_lyr.CreateField(ogr.FieldDefn(fname, ftype))

kec_records = []
kec_lyr.ResetReading()
gpkg_ds.StartTransaction()
for kf in kec_lyr:
    fid = kf.GetFID()
    m = kec_meta[fid]
    r_ha = round(m["rakyat_px"] * 0.01, 2)
    i_ha = round(m["industri_px"] * 0.01, 2)
    tot_ha = round(r_ha + i_ha, 2)
    area_km2 = m["area_ha"] / 100.0
    road_dens = round(road_len_by_kec[fid] / area_km2, 3) if area_km2 > 0 else 0.0

    # Weighted centroid of smallholder palm oil (or geometric centroid if 0)
    if m["rakyat_px"] > 0:
        cx = m["sum_x"] / m["rakyat_px"]
        cy = m["sum_y"] / m["rakyat_px"]
    else:
        cx, cy = m["geom_cx"], m["geom_cy"]

    snap_d, idx = kdtree.query([cx, cy])
    u_node = int(main_nodes[idx])
    d_km = round((dist_arr[u_node] + snap_d) / 1000.0, 2)
    t_min = round(time_arr[u_node] + (snap_d / 1000.0) / 15.0 * 60.0, 1)
    pks_id = int(nearest_pks[u_node])
    pks_name = pks_list[pks_id]["mill_name"] if pks_id >= 0 else "-"
    c25 = int(pks_count_25[u_node])
    c50 = int(pks_count_50[u_node])
    c75 = int(pks_count_75[u_node])

    if d_km <= 25.0:
        aks = "Tinggi"
    elif d_km <= 50.0:
        aks = "Sedang"
    else:
        aks = "Rendah"

    if r_ha >= 500.0 and (aks == "Rendah" or c50 <= 1):
        prio = "Prioritas 1 (Tinggi)"
    elif r_ha >= 200.0 and (aks == "Sedang" or c50 <= 2):
        prio = "Prioritas 2 (Sedang)"
    elif r_ha > 10.0:
        prio = "Prioritas 3 (Rendah)"
    else:
        prio = "Non-Sentra"

    kf.SetField("luas_wilayah_ha", round(m["area_ha"], 2))
    kf.SetField("sawit_rakyat_ha", r_ha)
    kf.SetField("sawit_industri_ha", i_ha)
    kf.SetField("total_sawit_ha", tot_ha)
    kf.SetField("kerapatan_jalan", road_dens)
    kf.SetField("jarak_pks_km", d_km)
    kf.SetField("waktu_menit", t_min)
    kf.SetField("pks_terdekat", pks_name)
    kf.SetField("jml_pks_25km", c25)
    kf.SetField("jml_pks_50km", c50)
    kf.SetField("jml_pks_75km", c75)
    kf.SetField("aksesibilitas", aks)
    kf.SetField("prioritas", prio)
    kec_lyr.SetFeature(kf)

    lon_c, lat_c, _ = ct_to_wgs.TransformPoint(cx, cy)
    kec_records.append({
        "kabupaten": m["kabupaten"],
        "kecamatan": m["kecamatan"],
        "luas_wilayah_ha": round(m["area_ha"], 2),
        "sawit_rakyat_ha": r_ha,
        "sawit_industri_ha": i_ha,
        "kerapatan_jalan": road_dens,
        "jarak_pks_km": d_km,
        "waktu_menit": t_min,
        "pks_terdekat": pks_name,
        "jml_pks_25km": c25,
        "jml_pks_50km": c50,
        "jml_pks_75km": c75,
        "aksesibilitas": aks,
        "prioritas": prio,
        "lon": round(lon_c, 5),
        "lat": round(lat_c, 5),
    })

    if r_ha >= 10.0:
        cf = ogr.Feature(cent_lyr.GetLayerDefn())
        pt = ogr.Geometry(ogr.wkbPoint)
        pt.AddPoint(cx, cy)
        cf.SetGeometry(pt)
        cf.SetField("kabupaten", m["kabupaten"])
        cf.SetField("kecamatan", m["kecamatan"])
        cf.SetField("sawit_rakyat_ha", r_ha)
        cf.SetField("jarak_pks_km", d_km)
        cf.SetField("waktu_menit", t_min)
        cf.SetField("pks_terdekat", pks_name)
        cf.SetField("jml_pks_50km", c50)
        cf.SetField("aksesibilitas", aks)
        cf.SetField("prioritas", prio)
        cent_lyr.CreateFeature(cf)

        # Trace shortest path from u_node to PKS
        line = ogr.Geometry(ogr.wkbLineString)
        line.AddPoint(cx, cy)
        cur = u_node
        steps = 0
        while cur != -1 and steps < 50000:
            px, py = node_coords[cur]
            line.AddPoint(px, py)
            cur = int(parent_node[cur])
            steps += 1
        if pks_id >= 0:
            line.AddPoint(pks_list[pks_id]["x"], pks_list[pks_id]["y"])
        rf = ogr.Feature(route_lyr.GetLayerDefn())
        rf.SetGeometry(line)
        rf.SetField("kabupaten", m["kabupaten"])
        rf.SetField("kecamatan", m["kecamatan"])
        rf.SetField("pks_terdekat", pks_name)
        rf.SetField("sawit_rakyat_ha", r_ha)
        rf.SetField("jarak_km", d_km)
        rf.SetField("waktu_menit", t_min)
        rf.SetField("aksesibilitas", aks)
        route_lyr.CreateFeature(rf)

gpkg_ds.CommitTransaction()

# ---------------------------------------------------------
# 6. AGGREGATE TO KABUPATEN & BUILD SERVICE AREA POLYGONS
# ---------------------------------------------------------
print("\n=== 6. Aggregating Kabupaten & Building Service Area Polygons ===")
kab_stats = defaultdict(lambda: {
    "sawit_rakyat_ha": 0.0, "sawit_industri_ha": 0.0,
    "jml_kec": 0, "sum_jarak": 0.0, "sentra_kec": 0,
    "rakyat_25km": 0.0, "rakyat_50km": 0.0, "rakyat_tinggi": 0.0,
    "rakyat_sedang": 0.0, "rakyat_rendah": 0.0, "pks_count": 0
})

for rec in kec_records:
    k = rec["kabupaten"]
    ks = kab_stats[k]
    ks["sawit_rakyat_ha"] += rec["sawit_rakyat_ha"]
    ks["sawit_industri_ha"] += rec["sawit_industri_ha"]
    ks["jml_kec"] += 1
    if rec["sawit_rakyat_ha"] > 0:
        ks["sum_jarak"] += rec["jarak_pks_km"]
        ks["sentra_kec"] += 1
    if rec["jarak_pks_km"] <= 25.0:
        ks["rakyat_25km"] += rec["sawit_rakyat_ha"]
    if rec["jarak_pks_km"] <= 50.0:
        ks["rakyat_50km"] += rec["sawit_rakyat_ha"]
    if rec["aksesibilitas"] == "Tinggi":
        ks["rakyat_tinggi"] += rec["sawit_rakyat_ha"]
    elif rec["aksesibilitas"] == "Sedang":
        ks["rakyat_sedang"] += rec["sawit_rakyat_ha"]
    else:
        ks["rakyat_rendah"] += rec["sawit_rakyat_ha"]

# Count PKS inside each kabupaten polygon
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
            pt.AddPoint(m["x"], m["y"])
            if kg.Contains(pt):
                pks_cnt += 1
    ks = kab_stats[kname]
    r_ha = round(ks["sawit_rakyat_ha"], 2)
    i_ha = round(ks["sawit_industri_ha"], 2)
    avg_d = round(ks["sum_jarak"] / ks["sentra_kec"], 2) if ks["sentra_kec"] > 0 else 0.0
    pct50 = round(100.0 * ks["rakyat_50km"] / r_ha, 1) if r_ha > 0 else 0.0
    prod_est = 15.0  # BPS/Kementan average ~15 ton TBS/ha/yr

    kf.SetField("sawit_rakyat_ha", r_ha)
    kf.SetField("sawit_industri_ha", i_ha)
    kf.SetField("total_sawit_ha", round(r_ha + i_ha, 2))
    kf.SetField("jumlah_pks", pks_cnt)
    kf.SetField("rata_jarak_km", avg_d)
    kf.SetField("pct_terjangkau_50km", pct50)
    kf.SetField("produktivitas_est_tph", prod_est)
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

# Service Area Polygons (25, 50, 75 km) from road nodes within each threshold
if gpkg_ds.GetLayerByName("area_layanan_pks"):
    gpkg_ds.DeleteLayer("area_layanan_pks")
sa_lyr = gpkg_ds.CreateLayer("area_layanan_pks", srs=utm48s, geom_type=ogr.wkbMultiPolygon)
sa_lyr.CreateField(ogr.FieldDefn("radius_km", ogr.OFTInteger))
sa_lyr.CreateField(ogr.FieldDefn("label", ogr.OFTString))

# Build fast grid-buffered service area polygons (500m grid cells around reachable road nodes)
# Using shapely or OGR UnionCascaded on sampled nodes (every 500m) clipped to Lampung
from shapely.geometry import MultiPoint, shape as shp_shape
from shapely.ops import unary_union
import shapely.wkb as shp_wkb

prov_shp = shp_wkb.loads(bytes(prov_geom.ExportToWkb()))
for rad_km, buf_m, lbl in [(75, 2500, "Area Layanan <= 75 km"), (50, 2500, "Area Layanan <= 50 km"), (25, 2500, "Area Layanan <= 25 km")]:
    pts_idx = np.where((dist_arr <= rad_km * 1000.0))[0]
    # Subsample to 500m grid to make union super fast & clean
    seen_cells = set()
    sampled = []
    for idx in pts_idx:
        x, y = node_coords[idx]
        cell = (int(x // 500), int(y // 500))
        if cell not in seen_cells:
            seen_cells.add(cell)
            sampled.append((x, y))
    if sampled:
        mp = MultiPoint(sampled).buffer(buf_m, quad_segs=4)
        clipped = mp.intersection(prov_shp)
        geom = ogr.CreateGeometryFromWkb(shp_wkb.dumps(clipped))
        if geom.GetGeometryType() == ogr.wkbPolygon:
            mp_geom = ogr.Geometry(ogr.wkbMultiPolygon)
            mp_geom.AddGeometry(geom)
            geom = mp_geom
        sf = ogr.Feature(sa_lyr.GetLayerDefn())
        sf.SetGeometry(geom)
        sf.SetField("radius_km", rad_km)
        sf.SetField("label", lbl)
        sa_lyr.CreateFeature(sf)
        print(f"Created service area polygon: {lbl} ({len(sampled)} grid cells)")

gpkg_ds = None

# Save summary JSON for WebGIS & reporting
summary = {
    "provinsi": "Lampung",
    "crs": "EPSG:32748 (WGS 84 / UTM Zone 48S)",
    "total_sawit_rakyat_ha": round(total_rakyat_ha, 2),
    "total_sawit_industri_ha": round(total_industri_ha, 2),
    "jumlah_pks_lampung": sum(1 for m in pks_list if m["dalam_lampung"] == 1),
    "jumlah_pks_analisis": len(pks_list),
    "kabupaten": sorted(kab_summary, key=lambda x: x["sawit_rakyat_ha"], reverse=True),
    "kecamatan": sorted(kec_records, key=lambda x: x["sawit_rakyat_ha"], reverse=True),
    "pks": pks_list,
}
with open(STATS_JSON, "w", encoding="utf-8") as f:
    json.dump(summary, f, indent=2, ensure_ascii=False)

print(f"\nALL SPATIAL ANALYSIS COMPLETE in {time.time()-t0:.1f}s!")
