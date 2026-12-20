#!/usr/bin/env python3
"""Googleドライブの STEM フォルダを読んで stem-data.js を更新する。

ドライブ側のルール: 共有フォルダ直下に「曲名_stem_BPM160」という名前のサブフォルダを置く。
  - 曲名 … セトリのデータ(setlist-data.js)の曲名と同じ表記
  - _BPM160 … 省略可。あればBPMとして楽曲データに反映される
フォルダが「リンクを知っている全員が閲覧可」になっている必要がある。
"""
import html
import json
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

FOLDER_ID = "1Dkm-LwvDkkP0c4B9H_i9mwPUW9gWQhMa"
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "stem-data.js"


def fetch_entries():
    url = f"https://drive.google.com/embeddedfolderview?id={FOLDER_ID}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        page = r.read().decode("utf-8", "replace")
    found = re.findall(
        r'<a href="(https://drive\.google\.com/[^"]+)"[^>]*>.*?<div class="flip-entry-title">([^<]*)</div>',
        page, re.S)
    return [(html.unescape(u), html.unescape(n).strip()) for u, n in found]


def known_songs():
    js = (ROOT / "setlist-data.js").read_text(encoding="utf-8")
    code = js + ";console.log(JSON.stringify([...new Set(performances.flatMap(p=>p.setlist).map(normalize))]))"
    out = subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout
    return set(json.loads(out))


def main():
    entries = fetch_entries()
    if not entries:
        print("フォルダの中身が取得できなかったので、何も変更しません。", file=sys.stderr)
        return 1
    songs = known_songs()
    data, unmatched = {}, []
    for url, name in entries:
        m = re.fullmatch(r"(.+?)_stem(?:_BPM(\d+(?:\.\d+)?))?.*", name)
        if not m or m.group(1) not in songs:
            unmatched.append(name)
            continue
        song, bpm = m.group(1), m.group(2)
        item = {"stem": url}
        if bpm:
            f = float(bpm)
            item["bpm"] = int(f) if f == int(f) else f
        data[song] = item

    lines = [
        "// 自動生成: scripts/sync_stem.py が Googleドライブの STEM フォルダから作ります。手で編集しないでください。",
        "// song-meta.js の内容に、STEMリンクとBPMを上書きして反映します。",
        "(function () {",
        "  const stemData = " + json.dumps(data, ensure_ascii=False, indent=2).replace("\n", "\n  ") + ";",
        "  Object.keys(stemData).forEach(function (song) {",
        "    songMeta[song] = Object.assign({}, songMeta[song], stemData[song]);",
        "  });",
        "})();",
    ]
    if unmatched:
        lines.insert(2, "// 曲名が一致せず反映されなかったフォルダ: " + " / ".join(unmatched))
    text = "\n".join(lines) + "\n"
    old = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
    if text != old:
        OUT.write_text(text, encoding="utf-8")
        print(f"更新: {len(data)}曲を反映。未一致: {unmatched or 'なし'}")
    else:
        print("変更なし")
    return 0


if __name__ == "__main__":
    sys.exit(main())
