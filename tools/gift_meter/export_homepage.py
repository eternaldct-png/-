"""ホームページに置く gift-meter.html と、アイコン一式を書き出す。

使い方: python3 tools/gift_meter/export_homepage.py <colorsing/guide フォルダのパス>
"""
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
import gift_meter_web

out = Path(sys.argv[1]) / "gift-meter.html"
out.write_text(gift_meter_web.render_page(homepage=True), encoding="utf-8")
print(out)
for src in sorted((Path(__file__).parent / "icon").glob("gift-meter-*")):
    print(shutil.copy(src, out.parent))
