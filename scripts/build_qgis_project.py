import glob
import os

os.environ["QT_QPA_FONTDIR"] = r"C:\Windows\Fonts"
os.environ["QT_QPA_PLATFORM"] = "windows"

from qgis.core import (
    QgsApplication,
    QgsProject,
    QgsCoordinateReferenceSystem,
    QgsVectorLayer,
    QgsRasterLayer,
    QgsFillSymbol,
    QgsLineSymbol,
    QgsMarkerSymbol,
    QgsCategorizedSymbolRenderer,
    QgsRendererCategory,
    QgsGraduatedSymbolRenderer,
    QgsRendererRange,
    QgsSingleSymbolRenderer,
    QgsPalettedRasterRenderer,
    QgsPalLayerSettings,
    QgsVectorLayerSimpleLabeling,
    QgsTextFormat,
    QgsTextBufferSettings,
    QgsPrintLayout,
    QgsLayoutItemMap,
    QgsLayoutItemLabel,
    QgsLayoutItemLegend,
    QgsLayoutItemScaleBar,
    QgsLayoutItemShape,
    QgsLayoutPoint,
    QgsLayoutSize,
    QgsLayoutExporter,
    QgsUnitTypes,
    QgsLegendStyle,
)
from qgis.PyQt.QtGui import QColor, QFont
from qgis.PyQt.QtCore import Qt

QgsApplication.setPrefixPath(r"C:\Program Files\QGIS 3.44.14\apps\qgis-ltr", True)
qgs = QgsApplication([], False)
qgs.initQgis()

WORKSPACE = os.path.abspath(".")
GPKG = os.path.join(WORKSPACE, "data/processed/lampung_tengah_sawit_pks.gpkg")
RASTER = os.path.join(WORKSPACE, "data/processed/tutupan_sawit_lamteng_utm48s.tif")
QGS_OUT = os.path.join(WORKSPACE, "Lampung_Sawit_PKS_Analisis.qgz")
MAPS_DIR = os.path.join(WORKSPACE, "outputs/maps")
os.makedirs(MAPS_DIR, exist_ok=True)

# Clean old PNGs
for old_png in glob.glob(os.path.join(MAPS_DIR, "*.png")):
    os.remove(old_png)

proj = QgsProject.instance()
proj.clear()
crs_utm48s = QgsCoordinateReferenceSystem("EPSG:32748")
proj.setCrs(crs_utm48s)
proj.setTitle("Analisis Spasial Sawit Rakyat dan Aksesibilitas PKS - Kabupaten Lampung Tengah")

def add_gpkg_layer(table_name, display_name, subset=""):
    uri = f"{GPKG}|layername={table_name}"
    if subset:
        uri += f"|subset={subset}"
    lyr = QgsVectorLayer(uri, display_name, "ogr")
    if not lyr.isValid():
        raise RuntimeError(f"Invalid layer: {table_name}")
    proj.addMapLayer(lyr, False)
    return lyr

def make_fill(color_hex, border_hex="#334155", border_w=0.25, alpha=255):
    sym = QgsFillSymbol.createSimple({})
    sl = sym.symbolLayer(0)
    c = QColor(color_hex)
    c.setAlpha(alpha)
    sl.setColor(c)
    sl.setStrokeColor(QColor(border_hex))
    sl.setStrokeWidth(border_w)
    return sym

def make_line(color_hex, width=0.4, pen_style=Qt.SolidLine):
    sym = QgsLineSymbol.createSimple({})
    sl = sym.symbolLayer(0)
    sl.setColor(QColor(color_hex))
    sl.setWidth(width)
    sl.setPenStyle(pen_style)
    return sym

def make_marker(color_hex, size=3.2, shape="circle", border_hex="#111827", border_w=0.3):
    return QgsMarkerSymbol.createSimple({
        "name": shape,
        "color": color_hex,
        "outline_color": border_hex,
        "outline_width": str(border_w),
        "size": str(size),
    })

def set_labels(lyr, field_name, size=7, bold=False, color="#0f172a"):
    pal = QgsPalLayerSettings()
    pal.fieldName = field_name
    pal.enabled = True
    tf = QgsTextFormat()
    font = QFont("Arial", int(round(size)))
    font.setBold(bold)
    tf.setFont(font)
    tf.setSize(size)
    tf.setColor(QColor(color))
    buf = QgsTextBufferSettings()
    buf.setEnabled(True)
    buf.setSize(0.9)
    buf.setColor(QColor("#ffffff"))
    tf.setBuffer(buf)
    pal.setFormat(tf)
    lyr.setLabeling(QgsVectorLayerSimpleLabeling(pal))
    lyr.setLabelsEnabled(True)

print("Loading and styling Lampung Tengah layers...")

# Basemaps (XYZ)
osm_url = "type=xyz&url=https://tile.openstreetmap.org/{z}/{x}/{y}.png&zmax=19&zmin=0"
lyr_osm = QgsRasterLayer(osm_url, "Basemap OpenStreetMap", "wms")
proj.addMapLayer(lyr_osm, False)

sat_url = "type=xyz&url=https://mt1.google.com/vt/lyrs=s&x={x}&y={y}&z={z}&zmax=20&zmin=0"
lyr_sat = QgsRasterLayer(sat_url, "Citra Google Satellite", "wms")
proj.addMapLayer(lyr_sat, False)

# Batas Administrasi
lyr_kab = add_gpkg_layer("batas_kabupaten", "Batas Kabupaten Lampung Tengah")
lyr_kab.setRenderer(QgsSingleSymbolRenderer(
    QgsFillSymbol.createSimple({"color": "0,0,0,0", "outline_color": "#0f172a", "outline_width": "0.85"})
))

lyr_kec = add_gpkg_layer("batas_kecamatan", "Batas Kecamatan Lampung Tengah")
lyr_kec.setRenderer(QgsSingleSymbolRenderer(
    QgsFillSymbol.createSimple({"color": "248,250,252,180", "outline_color": "#475569", "outline_width": "0.35"})
))
set_labels(lyr_kec, "NAME_3", size=7, bold=True, color="#1e293b")

# Raster Descals 2024 (clipped to Lampung Tengah)
lyr_raster = QgsRasterLayer(RASTER, "Tutupan Sawit Descals 2024 (10m)")
classes = [
    QgsPalettedRasterRenderer.Class(1, QColor("#7c3aed"), "Sawit Industri (1)"),
    QgsPalettedRasterRenderer.Class(2, QColor("#16a34a"), "Sawit Rakyat / Smallholder (2)"),
]
lyr_raster.setRenderer(QgsPalettedRasterRenderer(lyr_raster.dataProvider(), 1, classes))
proj.addMapLayer(lyr_raster, False)

# Koroplet Luas Sawit Rakyat per Kecamatan
lyr_koroplet = add_gpkg_layer("batas_kecamatan", "Luas Sawit Rakyat per Kecamatan (ha)")
ranges_kor = [
    QgsRendererRange(0, 100, make_fill("#f0fdf4", "#475569", 0.3), "0 - 100 ha"),
    QgsRendererRange(100, 500, make_fill("#bbf7d0", "#475569", 0.3), "100 - 500 ha"),
    QgsRendererRange(500, 1500, make_fill("#4ade80", "#475569", 0.3), "500 - 1.500 ha"),
    QgsRendererRange(1500, 3000, make_fill("#16a34a", "#475569", 0.3), "1.500 - 3.000 ha"),
    QgsRendererRange(3000, 15000, make_fill("#14532d", "#475569", 0.3), "> 3.000 ha"),
]
lyr_koroplet.setRenderer(QgsGraduatedSymbolRenderer("sawit_rakyat_ha", ranges_kor))
set_labels(lyr_koroplet, "NAME_3", size=7, bold=True, color="#0f172a")

# Sentra Kebun Sawit Rakyat (Centroid Kecamatan)
lyr_sentra = add_gpkg_layer("sentra_kebun_rakyat", "Sentra Kebun Sawit Rakyat (Centroid)")
ranges_sentra = [
    QgsRendererRange(10, 200, make_marker("#86efac", 2.4), "10 - 200 ha"),
    QgsRendererRange(200, 1000, make_marker("#22c55e", 3.6), "200 - 1.000 ha"),
    QgsRendererRange(1000, 3000, make_marker("#15803d", 5.0), "1.000 - 3.000 ha"),
    QgsRendererRange(3000, 15000, make_marker("#14532d", 6.5), "> 3.000 ha"),
]
lyr_sentra.setRenderer(QgsGraduatedSymbolRenderer("sawit_rakyat_ha", ranges_sentra))

# Lokasi PKS
lyr_pks = add_gpkg_layer("lokasi_pks", "Lokasi Pabrik Kelapa Sawit (PKS)")
cats_pks = [
    QgsRendererCategory("Besar (>60 ton/jam)", make_marker("#dc2626", 5.2, "diamond", "#ffffff", 0.4), "Besar (>60 ton TBS/jam)"),
    QgsRendererCategory("Sedang (30-60 ton/jam)", make_marker("#f97316", 4.2, "diamond", "#ffffff", 0.4), "Sedang (30-60 ton TBS/jam)"),
    QgsRendererCategory("Kecil (<30 ton/jam)", make_marker("#eab308", 3.5, "diamond", "#111827", 0.35), "Kecil (<30 ton TBS/jam)"),
    QgsRendererCategory("Tidak Diketahui", make_marker("#64748b", 3.2, "triangle", "#ffffff", 0.35), "Kapasitas Tidak Diketahui"),
]
lyr_pks.setRenderer(QgsCategorizedSymbolRenderer("kapasitas_kelas", cats_pks))
set_labels(lyr_pks, "mill_name", size=7, bold=True, color="#7f1d1d")

# Jaringan Jalan
lyr_jalan = add_gpkg_layer("jaringan_jalan", "Jaringan Jalan (Zona Jarak PKS)")
cats_jln = [
    QgsRendererCategory("0 - 25 km", make_line("#15803d", 0.35), "0 - 25 km dari PKS"),
    QgsRendererCategory("25 - 50 km", make_line("#eab308", 0.35), "25 - 50 km dari PKS"),
    QgsRendererCategory("50 - 75 km", make_line("#f97316", 0.35), "50 - 75 km dari PKS"),
    QgsRendererCategory("> 75 km", make_line("#dc2626", 0.35), "> 75 km dari PKS"),
    QgsRendererCategory("Tidak Terjangkau", make_line("#94a3b8", 0.2), "Tidak Terjangkau"),
]
lyr_jalan.setRenderer(QgsCategorizedSymbolRenderer("zona_layanan", cats_jln))

# Rute Kebun ke PKS
lyr_rute = add_gpkg_layer("rute_kebun_ke_pks", "Rute Kebun ke PKS Terdekat")
lyr_rute.setRenderer(QgsSingleSymbolRenderer(make_line("#0284c7", 0.6, Qt.DashLine)))

# Area Layanan PKS
lyr_sa = add_gpkg_layer("area_layanan_pks", "Area Layanan PKS (25, 50, 75 km)")
cats_sa = [
    QgsRendererCategory(25, make_fill("#22c55e", "#15803d", 0.3, 145), "Radius Layanan <= 25 km"),
    QgsRendererCategory(50, make_fill("#facc15", "#ca8a04", 0.3, 125), "Radius Layanan <= 50 km"),
    QgsRendererCategory(75, make_fill("#fb923c", "#ea580c", 0.3, 105), "Radius Layanan <= 75 km"),
]
lyr_sa.setRenderer(QgsCategorizedSymbolRenderer("radius_km", cats_sa))

# Jarak Tempuh PKS Terdekat (Kecamatan)
lyr_jarak = add_gpkg_layer("batas_kecamatan", "Jarak Tempuh ke PKS Terdekat (km)")
ranges_jrk = [
    QgsRendererRange(0, 15, make_fill("#15803d", "#334155", 0.25), "0 - 15 km (Sangat Dekat)"),
    QgsRendererRange(15, 25, make_fill("#86efac", "#334155", 0.25), "15 - 25 km (Dekat)"),
    QgsRendererRange(25, 35, make_fill("#fde047", "#334155", 0.25), "25 - 35 km (Sedang)"),
    QgsRendererRange(35, 50, make_fill("#fb923c", "#334155", 0.25), "35 - 50 km (Jauh)"),
    QgsRendererRange(50, 500, make_fill("#dc2626", "#334155", 0.25), "> 50 km (Sangat Jauh)"),
]
lyr_jarak.setRenderer(QgsGraduatedSymbolRenderer("jarak_pks_km", ranges_jrk))
set_labels(lyr_jarak, "NAME_3", size=7, bold=False, color="#0f172a")

# Tingkat Aksesibilitas
lyr_aks = add_gpkg_layer("batas_kecamatan", "Tingkat Aksesibilitas Sawit Rakyat")
cats_aks = [
    QgsRendererCategory("Tinggi", make_fill("#22c55e", "#334155", 0.25), "Aksesibilitas Tinggi (<= 25 km)"),
    QgsRendererCategory("Sedang", make_fill("#facc15", "#334155", 0.25), "Aksesibilitas Sedang (25 - 50 km)"),
    QgsRendererCategory("Rendah", make_fill("#ef4444", "#334155", 0.25), "Aksesibilitas Rendah (> 50 km)"),
]
lyr_aks.setRenderer(QgsCategorizedSymbolRenderer("aksesibilitas", cats_aks))
set_labels(lyr_aks, "NAME_3", size=7, bold=False, color="#0f172a")

# Wilayah Prioritas Intervensi
lyr_prio = add_gpkg_layer("batas_kecamatan", "Wilayah Prioritas Intervensi")
cats_prio = [
    QgsRendererCategory("Prioritas 1 (Tinggi)", make_fill("#b91c1c", "#1e293b", 0.28), "Prioritas 1 (Luas >=500 ha & Akses Rendah/<=1 PKS)"),
    QgsRendererCategory("Prioritas 2 (Sedang)", make_fill("#f97316", "#334155", 0.25), "Prioritas 2 (Luas >=200 ha & Akses Sedang)"),
    QgsRendererCategory("Prioritas 3 (Rendah)", make_fill("#fef08a", "#64748b", 0.22), "Prioritas 3 (Sentra Terjangkau)"),
    QgsRendererCategory("Non-Sentra", make_fill("#f1f5f9", "#cbd5e1", 0.18), "Non-Sentra (< 10 ha)"),
]
lyr_prio.setRenderer(QgsCategorizedSymbolRenderer("prioritas", cats_prio))
set_labels(lyr_prio, "NAME_3", size=7, bold=False, color="#0f172a")

# Organize Layer Tree
root = proj.layerTreeRoot()
grp_pks = root.addGroup("Pabrik Kelapa Sawit (PKS) & Rute")
grp_kebun = root.addGroup("Sebaran Kebun Sawit")
grp_aks = root.addGroup("Analisis Aksesibilitas & Prioritas")
grp_admin = root.addGroup("Batas Administrasi")
grp_base = root.addGroup("Basemap (Opsional)")

for lyr, grp, vis in [
    (lyr_pks, grp_pks, True),
    (lyr_rute, grp_pks, True),
    (lyr_jalan, grp_pks, False),
    (lyr_sentra, grp_kebun, False),
    (lyr_raster, grp_kebun, True),
    (lyr_koroplet, grp_kebun, False),
    (lyr_prio, grp_aks, False),
    (lyr_aks, grp_aks, True),
    (lyr_jarak, grp_aks, False),
    (lyr_sa, grp_aks, False),
    (lyr_kab, grp_admin, True),
    (lyr_kec, grp_admin, False),
    (lyr_osm, grp_base, False),
    (lyr_sat, grp_base, False),
]:
    node = grp.addLayer(lyr)
    node.setItemVisibilityChecked(vis)

# Extent strictly Lampung Tengah
lamteng_ext = lyr_kab.extent()
lamteng_ext.scale(1.12)

def build_layout(name, title, subtitle, layers_list):
    lm = proj.layoutManager()
    existing = lm.layoutByName(name)
    if existing:
        lm.removeLayout(existing)

    layout = QgsPrintLayout(proj)
    layout.initializeDefaults()
    layout.setName(name)
    page = layout.pageCollection().page(0)
    page.setPageSize("A4", page.Landscape)

    border = QgsLayoutItemShape(layout)
    border.setShapeType(QgsLayoutItemShape.Rectangle)
    border.attemptMove(QgsLayoutPoint(5, 5, QgsUnitTypes.LayoutMillimeters))
    border.attemptResize(QgsLayoutSize(287, 200, QgsUnitTypes.LayoutMillimeters))
    layout.addLayoutItem(border)

    map_item = QgsLayoutItemMap(layout)
    map_item.attemptMove(QgsLayoutPoint(8, 8, QgsUnitTypes.LayoutMillimeters))
    map_item.attemptResize(QgsLayoutSize(201, 194, QgsUnitTypes.LayoutMillimeters))
    map_item.setCrs(crs_utm48s)
    map_item.setLayers(layers_list)
    map_item.setKeepLayerSet(True)
    map_item.zoomToExtent(lamteng_ext)
    map_item.setFrameEnabled(True)

    grid = map_item.grid()
    grid.setEnabled(True)
    grid.setIntervalX(25000)
    grid.setIntervalY(25000)
    grid.setAnnotationEnabled(True)
    grid.setAnnotationPrecision(0)
    grid.setAnnotationFont(QFont("Arial", 6))
    grid.setGridLineColor(QColor(148, 163, 184, 90))
    grid.setGridLineWidth(0.15)
    layout.addLayoutItem(map_item)

    lbl_title = QgsLayoutItemLabel(layout)
    lbl_title.setText(title)
    lbl_title.setFont(QFont("Arial", 10, QFont.Bold))
    lbl_title.setHAlign(Qt.AlignCenter)
    lbl_title.setVAlign(Qt.AlignVCenter)
    lbl_title.attemptMove(QgsLayoutPoint(221, 10, QgsUnitTypes.LayoutMillimeters))
    lbl_title.attemptResize(QgsLayoutSize(68, 21, QgsUnitTypes.LayoutMillimeters))
    lbl_title.setFrameEnabled(True)
    layout.addLayoutItem(lbl_title)

    lbl_sub = QgsLayoutItemLabel(layout)
    lbl_sub.setText(subtitle)
    lbl_sub.setFont(QFont("Arial", 8))
    lbl_sub.setHAlign(Qt.AlignCenter)
    lbl_sub.attemptMove(QgsLayoutPoint(221, 32, QgsUnitTypes.LayoutMillimeters))
    lbl_sub.attemptResize(QgsLayoutSize(68, 9, QgsUnitTypes.LayoutMillimeters))
    layout.addLayoutItem(lbl_sub)

    lbl_north = QgsLayoutItemLabel(layout)
    lbl_north.setText("U\n▲\nN")
    lbl_north.setFont(QFont("Arial", 10, QFont.Bold))
    lbl_north.setHAlign(Qt.AlignCenter)
    lbl_north.attemptMove(QgsLayoutPoint(248, 42, QgsUnitTypes.LayoutMillimeters))
    lbl_north.attemptResize(QgsLayoutSize(14, 15, QgsUnitTypes.LayoutMillimeters))
    layout.addLayoutItem(lbl_north)

    scalebar = QgsLayoutItemScaleBar(layout)
    scalebar.setStyle("Single Box")
    scalebar.setLinkedMap(map_item)
    scalebar.applyDefaultSize()
    scalebar.setUnits(QgsUnitTypes.DistanceKilometers)
    scalebar.setUnitLabel("km")
    scalebar.setNumberOfSegments(2)
    scalebar.setNumberOfSegmentsLeft(0)
    scalebar.setUnitsPerSegment(15)
    scalebar.setFont(QFont("Arial", 7))
    scalebar.attemptMove(QgsLayoutPoint(223, 58, QgsUnitTypes.LayoutMillimeters))
    scalebar.attemptResize(QgsLayoutSize(64, 11, QgsUnitTypes.LayoutMillimeters))
    layout.addLayoutItem(scalebar)

    legend = QgsLayoutItemLegend(layout)
    legend.setTitle("LEGENDA")
    legend.setLinkedMap(map_item)
    legend.setAutoUpdateModel(False)
    model = legend.model()
    lroot = model.rootGroup()
    lroot.clear()
    for lyr in layers_list:
        lroot.addLayer(lyr)
    legend.setStyleFont(QgsLegendStyle.Title, QFont("Arial", 8, QFont.Bold))
    legend.setStyleFont(QgsLegendStyle.Subgroup, QFont("Arial", 7, QFont.Bold))
    legend.setStyleFont(QgsLegendStyle.SymbolLabel, QFont("Arial", 6))
    legend.setSymbolHeight(3.0)
    legend.setSymbolWidth(5.0)
    legend.setBoxSpace(1.5)
    legend.setResizeToContents(False)
    legend.attemptMove(QgsLayoutPoint(221, 71, QgsUnitTypes.LayoutMillimeters))
    legend.attemptResize(QgsLayoutSize(68, 95, QgsUnitTypes.LayoutMillimeters))
    legend.setFrameEnabled(True)
    layout.addLayoutItem(legend)

    lbl_meta = QgsLayoutItemLabel(layout)
    lbl_meta.setText(
        "Wilayah Studi: Kab. Lampung Tengah\n"
        "Sistem Koordinat: WGS 84 / UTM 48S\n"
        "Sumber Data:\n"
        "- Batas Adm.: GADM v4.1 (2024)\n"
        "- Kebun Sawit: Descals dkk. (2024, 10m)\n"
        "- Lokasi PKS: Trase Indonesia Mills\n"
        "- Jaringan Jalan: OpenStreetMap"
    )
    lbl_meta.setFont(QFont("Arial", 6))
    lbl_meta.attemptMove(QgsLayoutPoint(221, 168, QgsUnitTypes.LayoutMillimeters))
    lbl_meta.attemptResize(QgsLayoutSize(68, 34, QgsUnitTypes.LayoutMillimeters))
    lbl_meta.setFrameEnabled(True)
    layout.addLayoutItem(lbl_meta)

    lm.addLayout(layout)

    exporter = QgsLayoutExporter(layout)
    img_settings = QgsLayoutExporter.ImageExportSettings()
    img_settings.dpi = 180
    out_png = os.path.join(MAPS_DIR, f"{name}.png")
    res = exporter.exportToImage(out_png, img_settings)
    print(f"Layout {name} exported -> {res == QgsLayoutExporter.Success}")

layouts_spec = [
    ("01_Peta_Administrasi_Lampung_Tengah", "PETA ADMINISTRASI\nKAB. LAMPUNG TENGAH", "28 Kecamatan Wilayah Studi", [lyr_kab, lyr_kec]),
    ("02_Peta_Sebaran_Sawit_Rakyat_Kecamatan", "PETA SEBARAN LUAS\nSAWIT RAKYAT (KECAMATAN)", "Kabupaten Lampung Tengah (Descals 2024)", [lyr_kab, lyr_koroplet]),
    ("03_Peta_Lokasi_PKS_Lampung_Tengah", "PETA LOKASI PABRIK\nKELAPA SAWIT (PKS)", "Kab. Lampung Tengah & Sekitarnya", [lyr_pks, lyr_kab, lyr_kec]),
    ("04_Peta_Overlay_Kebun_Jalan_PKS", "PETA TUMPANG SUSUN\nKEBUN, JALAN, DAN PKS", "Hubungan Spasial di Kab. Lampung Tengah", [lyr_pks, lyr_jalan, lyr_raster, lyr_kab]),
    ("05_Peta_Jarak_Tempuh_PKS_Terdekat", "PETA JARAK TEMPUH\nKE PKS TERDEKAT", "Analisis Jaringan Jalan Kab. Lampung Tengah", [lyr_pks, lyr_rute, lyr_kab, lyr_jarak]),
    ("06_Peta_Area_Layanan_PKS_25_50_75km", "PETA AREA LAYANAN PKS\n(25, 50, DAN 75 KM)", "Jangkauan Jaringan Jalan di Lampung Tengah", [lyr_pks, lyr_sa, lyr_kab, lyr_kec]),
    ("07_Peta_Tingkat_Aksesibilitas", "PETA TINGKAT AKSESIBILITAS\nSAWIT RAKYAT KE PKS", "Kelas Tinggi, Sedang, Rendah per Kecamatan", [lyr_pks, lyr_kab, lyr_aks]),
    ("08_Peta_Wilayah_Prioritas_Intervensi", "PETA WILAYAH PRIORITAS\nPENDAMPINGAN & JALAN", "Kecamatan Sentra di Kab. Lampung Tengah", [lyr_pks, lyr_kab, lyr_prio]),
]

for spec in layouts_spec:
    build_layout(*spec)

proj.write(QGS_OUT)
print("Saved Lampung Tengah QGIS project:", QGS_OUT)
qgs.exitQgis()
