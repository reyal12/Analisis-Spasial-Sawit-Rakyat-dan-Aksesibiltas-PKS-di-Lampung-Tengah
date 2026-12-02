import os
from osgeo import ogr, osr

os.environ["QT_QPA_FONTDIR"] = r"C:\Windows\Fonts"
os.environ["QT_QPA_PLATFORM"] = "windows"

GPKG = os.path.abspath("data/processed/lampung_tengah_sawit_pks.gpkg")
QGS_PATH = os.path.abspath("Lampung_Sawit_PKS_Analisis.qgz")

utm48s = osr.SpatialReference()
utm48s.ImportFromEPSG(32748)
utm48s.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)

ds = ogr.Open(GPKG, 1)

def create_empty_layer(name, gtype, fields):
    if ds.GetLayerByName(name):
        ds.DeleteLayer(name)
    lyr = ds.CreateLayer(name, srs=utm48s, geom_type=gtype)
    for fname, ftype in fields:
        lyr.CreateField(ogr.FieldDefn(fname, ftype))
    print(f"Created empty layer: {name}")

create_empty_layer("digitasi_pks_tambahan", ogr.wkbPoint, [
    ("nama_pks", ogr.OFTString),
    ("jenis_pengelola", ogr.OFTString),
    ("kapasitas_tph", ogr.OFTReal),
    ("sumber_validasi", ogr.OFTString),
    ("catatan", ogr.OFTString),
])

create_empty_layer("digitasi_kebun_sawit", ogr.wkbMultiPolygon, [
    ("nama_blok", ogr.OFTString),
    ("kecamatan", ogr.OFTString),
    ("status_kebun", ogr.OFTString),
    ("luas_ha", ogr.OFTReal),
    ("catatan", ogr.OFTString),
])

create_empty_layer("digitasi_jalan_kebun", ogr.wkbMultiLineString, [
    ("nama_jalan", ogr.OFTString),
    ("kondisi_jalan", ogr.OFTString),
    ("kecepatan_kmh", ogr.OFTReal),
    ("catatan", ogr.OFTString),
])

ds = None

# Add layers into QGIS project under "Digitasi Manual" group
from qgis.core import (
    QgsApplication, QgsProject, QgsVectorLayer,
    QgsFillSymbol, QgsLineSymbol, QgsMarkerSymbol, QgsSingleSymbolRenderer
)

QgsApplication.setPrefixPath(r"C:\Program Files\QGIS 3.44.14\apps\qgis-ltr", True)
qgs = QgsApplication([], False)
qgs.initQgis()

proj = QgsProject.instance()
proj.read(QGS_PATH)
root = proj.layerTreeRoot()

# Remove existing group if re-run
old_grp = root.findGroup("Digitasi Manual")
if old_grp:
    root.removeChildNode(old_grp)

grp_dig = root.insertGroup(0, "Digitasi Manual")

lyr_pks_d = QgsVectorLayer(f"{GPKG}|layername=digitasi_pks_tambahan", "Digitasi PKS Tambahan (Titik)", "ogr")
lyr_pks_d.setRenderer(QgsSingleSymbolRenderer(QgsMarkerSymbol.createSimple({
    "name": "star", "color": "#ec4899", "outline_color": "#ffffff", "outline_width": "0.4", "size": "4.5"
})))

lyr_kbn_d = QgsVectorLayer(f"{GPKG}|layername=digitasi_kebun_sawit", "Digitasi Kebun Sawit (Poligon)", "ogr")
lyr_kbn_d.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple({
    "color": "34,197,94,100", "outline_color": "#15803d", "outline_width": "0.6"
})))

lyr_jln_d = QgsVectorLayer(f"{GPKG}|layername=digitasi_jalan_kebun", "Digitasi Jalan Kebun (Garis)", "ogr")
lyr_jln_d.setRenderer(QgsSingleSymbolRenderer(QgsLineSymbol.createSimple({
    "color": "#f43f5e", "width": "0.7"
})))

for lyr in [lyr_pks_d, lyr_kbn_d, lyr_jln_d]:
    proj.addMapLayer(lyr, False)
    node = grp_dig.addLayer(lyr)
    node.setItemVisibilityChecked(True)

# Turn on Google Satellite basemap so user can digitize immediately
for lyr in proj.mapLayers().values():
    if lyr.name() == "Citra Google Satellite":
        n = root.findLayer(lyr.id())
        if n:
            n.setItemVisibilityChecked(True)

proj.write(QGS_PATH)
print("Updated QGIS project with Digitasi Manual group:", QGS_PATH)
qgs.exitQgis()
