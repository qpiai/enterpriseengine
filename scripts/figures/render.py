"""Render the README figures. The fork story uses the run in docs/examples/fork_tank.py.

INTER_FONT=inter.woff2 uv run --with playwright python scripts/figures/render.py   (needs Chromium and ffmpeg)
Add figure names to redraw only those.
"""

import base64
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "docs/assets"
FPS = 20
sys.path.insert(0, str(ROOT / "docs/examples"))
from fork_tank import experiment  # noqa: E402


def main():
    font = base64.b64encode(Path(os.environ["INTER_FONT"]).read_bytes()).decode()
    with sync_playwright() as p, TemporaryDirectory(dir=os.environ.get("TMPDIR")) as tmp:
        browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM"), args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": 1200, "height": 760})
        page.goto((HERE / "figures.html").as_uri())
        page.add_style_tag(
            content=f"@font-face{{font-family:Inter;src:url(data:font/woff2;base64,{font});font-weight:100 900}}"
        )
        page.evaluate("d => { window.DATA = d; draw('map', 0); return document.fonts.ready }", experiment())
        page.wait_for_timeout(500)
        page.screenshot(path=OUT / "company-map.png")
        figures = [("fork", 18, 16), ("loop", 19.2, 9), ("engine", 21, 20), ("tank", 15, 13), ("order", 19.8, 18.8)]
        for name, seconds, poster in [f for f in figures if not sys.argv[1:] or f[0] in sys.argv[1:]]:
            page.evaluate("a => draw(...a)", [name, poster])
            page.screenshot(path=OUT / f"{name}-still.png")
            for i in range(round(seconds * FPS)):
                page.evaluate("a => draw(...a)", [name, i / FPS])
                page.screenshot(path=f"{tmp}/{name}-{i:04}.png")
            palette = "split[a][b];[a]palettegen=max_colors=160:stats_mode=diff[p];[b][p]paletteuse=dither=none:diff_mode=rectangle"
            command = ["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", f"{tmp}/{name}-%04d.png"]
            subprocess.run([*command, "-vf", palette, str(OUT / f"{name}.gif")], check=True)
        browser.close()
    print(json.dumps({f.name: f.stat().st_size for f in OUT.iterdir()}))


if __name__ == "__main__":
    main()
