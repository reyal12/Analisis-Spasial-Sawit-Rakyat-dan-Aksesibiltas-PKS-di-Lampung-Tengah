import os
import re
import json
import urllib.request

os.makedirs("data/raw", exist_ok=True)

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

def fetch_text(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", errors="ignore")

# 1. Check Rainforest Alliance Universal Mill List page
try:
    html = fetch_text("https://www.rainforest-alliance.org/insights/the-universal-mill-list/")
    links = sorted(set(re.findall(r'https?://[^\s"\'<>]+(?:\.xlsx|\.csv|\.zip|universal-mill-list)[^\s"\'<>]*', html, re.I)))
    print("RA UML links:", links[:10])
except Exception as e:
    print("RA err:", e)

# 2. Check Trase dataset page
try:
    html = fetch_text("https://trase.earth/open-data/datasets/indonesia-palm-oil-mills")
    links = sorted(set(re.findall(r'https?://[^\s"\'<>]+(?:\.csv|\.zip|\.json|download)[^\s"\'<>]*', html, re.I)))
    print("Trase links:", links[:10])
except Exception as e:
    print("Trase err:", e)

# 3. Check GitHub / GFW / OpenData mirrors for UML
try:
    api = fetch_text("https://data-api.globalforestwatch.org/dataset/gfw_universal_mill_list/latest/assets")
    print("GFW assets:", api[:1000])
except Exception as e:
    print("GFW assets err:", e)
