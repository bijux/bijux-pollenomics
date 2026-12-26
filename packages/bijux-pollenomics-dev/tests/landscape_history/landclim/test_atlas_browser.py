"""Exercise file-release keyboard navigation in a locally installed browser."""

from html import unescape
import json
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.atlas_publication import publish

BROWSER = shutil.which("chromium") or shutil.which("google-chrome")
MAC_BROWSER = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
if not BROWSER and MAC_BROWSER.is_file():
    BROWSER = str(MAC_BROWSER)


@pytest.mark.skipif(BROWSER is None, reason="Chromium browser not installed")
def test_file_release_keeps_site_grid_and_window_support_distinct() -> None:
    root = Path(__file__).resolve().parents[5]
    (root / "artifacts").mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="atlas-browser-", dir=root / "artifacts") as parent:
        output = Path(parent) / "release"
        publish(root, output)
        index = output / "index.html"
        probe = r"""<script>window.addEventListener('load', () => {
          const d=document, p=d.getElementById('window'), g=d.getElementById('grid'),
                m=d.getElementById('metric'), q=d.getElementById('quality');
          const change=e=>e.dispatchEvent(new Event('change'));
          p.value='100';change(p);
          d.querySelector('[aria-label="Source site Bökesjön"]').dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true}));
          const pangaea=d.getElementById('selection').textContent;
          d.querySelector('[aria-label="Source site Bökesjön (Neotoma dataset 54001)"]').dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true}));
          const older=d.getElementById('selection').textContent;
          p.value='0';change(p);const younger=d.getElementById('selection').textContent;
          d.querySelector('[aria-label^="Grid 779,"]').dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true}));
          const colocated=d.getElementById('selection').textContent;
          m.value='cereals';change(m);g.value='1436';d.getElementById('show-grid').click();
          const zero=d.getElementById('selection').textContent, history=d.querySelector('#selection a').getAttribute('href');
          g.value='1336';p.value='350';change(p);d.getElementById('show-grid').click();
          const missing=d.getElementById('selection').textContent;
          const before=d.getElementById('support').textContent, headline=d.getElementById('headline').textContent, caption=d.getElementById('review-caption').textContent;
          q.value='high';change(q);
          const after=d.getElementById('support').textContent, filtered=d.getElementById('selection').textContent;
          p.value='700';m.value='change';q.value='all';change(p);g.value='1178';d.getElementById('show-grid').click();
          const mixedBefore=d.getElementById('selection').textContent;
          q.value='high';change(q);const mixedAfter=d.getElementById('selection').textContent;
          const mixedHidden=!d.querySelector('[aria-label^="Grid 1178,"]');
          p.value='7700';change(p);
          const olderPartial=d.getElementById('comparison').textContent;
          const marker=d.createElement('pre');marker.id='atlas-probe';marker.textContent=JSON.stringify({
            older,younger,pangaea,colocated,zero,history,missing,before,after,filtered,headline,
            headlineAfter:d.getElementById('headline').textContent, caption, captionAfter:d.getElementById('review-caption').textContent, figure:d.getElementById('review-figure').getAttribute('src'),
            outside:!!d.querySelector('[aria-label="Source site Kassjön"]'),
            olderPartial, mixedBefore,mixedAfter,mixedHidden, periodCount:p.options.length});d.body.append(marker);
        });</script>"""
        index.write_text(index.read_text().replace("</body>", probe + "</body>"))
        result = subprocess.run(
            [
                str(BROWSER),
                "--headless",
                "--disable-gpu",
                "--no-sandbox",
                "--disable-background-networking",
                f"--user-data-dir={parent}/profile",
                "--dump-dom",
                index.as_uri(),
            ],
            check=True,
            capture_output=True,
            text=True,
            timeout=45,
        )
        match = re.search(r'<pre id="atlas-probe">(.*?)</pre>', result.stdout)
        assert match, "The browser did not execute the atlas controls"
        seen = json.loads(unescape(match.group(1)))
        assert "Native rye pollen" not in seen["pangaea"]
        assert "13.4375°E, 55.57556°N (CRS84)" in seen["older"]
        assert "4 positive, 1 unreported" in seen["older"]
        assert "2 positive, 0 unreported" in seen["younger"]
        assert "Grid 779; 0–100 BP" in seen["colocated"]
        assert "Grid 1436" in seen["zero"] and "0%" in seen["zero"]
        assert "longitude 20–21°E, latitude 68–69°N" in seen["zero"]
        assert seen["history"] == "../cell-histories/cells/1436/history.csv"
        assert (
            root
            / "reports/science/swedish-landscape-history/cell-histories/cells/1436/history.csv"
        ).is_file()
        assert "Grid 1336" in seen["missing"] and "Unavailable" in seen["missing"]
        assert seen["before"] != seen["after"] and "outside" in seen["filtered"]
        assert seen["headline"] == seen["headlineAfter"]
        assert "21 cells" in seen["caption"] and "11 cells" in seen["captionAfter"]
        assert seen["figure"] == "review-figures-high-quality.svg"
        assert "percentage points" in seen["mixedBefore"]
        assert "outside" in seen["mixedAfter"] and seen["mixedHidden"]
        assert seen["outside"] and seen["periodCount"] == 25
        assert (
            "7700–8200 BP" in seen["olderPartial"]
            and "unavailable" in seen["olderPartial"]
        )
