# NucleiPocketViewer3D project status

**24 December 2026 · NucleiPocketViewer3D web viewer**

[Open NucleiPocketViewer3D](https://bugcube.github.io/NucleiPocketViewer3D/) in a WebGL-enabled browser. Develop the viewer on [development/web](https://github.com/BugCube/NucleiPocketViewer3D/tree/development/web). The [V1.0 release](https://github.com/BugCube/NucleiPocketViewer3D/releases/tag/v1.0) preserves the published viewer and its datasets. `main` remains at `3859a24`.

## Web development

- Develop the viewer in the browser. The original V1.0 script and datasets remain available for reproducing the published study.
- Double-click [Start-Web.cmd](Start-Web.cmd) for the local preview. Leave its console open while testing and press Ctrl+C there to stop. Use the printed URL, normally [http://127.0.0.1:8080/](http://127.0.0.1:8080/). The Python helper serves only the static files in [web/site/](web/site/). All viewer logic runs in the browser.
- Python serves the local preview and supports data export and browser tests. The preview needs only the Python standard library. The [web tools](web/requirements.txt) use openpyxl and Playwright. The published V1.0 viewer has its own environment.
- The [exporter](web/export.py) verifies the published workbook names and raw bytes, then reads the first four columns in worksheet order. [viewer.json](web/viewer.json) stores the original Plotly layout, camera presets, filters and marker style. Run `python -m web.export` to regenerate the dataset JSON and manifest. The browser verifies the checksum of each dataset it loads.
- The [web guide](web/README.md) covers controls, Excel import and browser tests. Plotly.js 4.1.1 and SheetJS CE 0.20.3 are bundled with their licenses. SheetJS loads in a worker only when a local workbook is opened.
- The plot stays square and uses 800 × 800 pixels when space permits. Narrow screens use fewer tick labels without changing coordinate ranges. The dataset picker supports substring search. **Open Excel File** reads the first sheet locally without sending the workbook to a server. Files are held only for the current page session.

## Public deployment

- GitHub Pages serves the root of [gh-pages at a77bdb6](https://github.com/BugCube/NucleiPocketViewer3D/commit/a77bdb66ebc98d0e148eef9d4e95c0cd6e90125c) with HTTPS enforced. This deployment contains the contents of [web/site at cfb43d4](https://github.com/BugCube/NucleiPocketViewer3D/tree/cfb43d4f28671e298c1fecfad7cce2a7c14d9d96/web/site) and an empty `.nojekyll` file. No merge into `main` was made.
- GitHub reported a successful build. The public URL returned HTTP 200 without authentication. All 32 served files (7,641,107 bytes), including all 21 datasets, matched the reviewed Git files byte for byte.
- On the live site in Microsoft Edge 159.0.4402.72, published JSON and local Excel imports matched the original workbooks for all 55,653 rows and 166,959 coordinates. All 1,344 filter combinations and error recovery checks passed. The camera test passed with 82 wheel inputs, 43 redraws and no WebGL context losses. The browser reported no errors. All 123 network requests were GETs to the public site.

## Verification

Both Windows Chromium 161.0.8219.4 and Microsoft Edge 159.0.4402.72 passed the standalone [web tests](web/tests.py) using a temporary local server with the site below a subdirectory. The browser checks use the original workbooks as their reference.

| Check | Result |
| --- | --- |
| Published data and local Excel import | Both paths matched the original data for all 21 workbooks. All 55,653 labels and row order matched. All 166,959 coordinate values were identical as 64-bit floats. Z colors and limits matched. |
| Filtering and plot style | All 1,344 filter combinations matched independent selections computed from the workbook rows, including the empty sentinel. Reversed axes, aspect ratio, marker style and hover formatting matched. |
| Camera behavior | Each run covered 82 wheel inputs, rotation, pan, filters, six presets, repeated selection and 21 dataset switches. There were 43 redraws and no WebGL context losses. |
| Loading and recovery | Only local static GET requests were observed. Cached datasets avoided a second fetch. Invalid files and checksum errors cleared the plot. A delayed response could not replace a newer selection. |
| Reproducible export | All 21 exported datasets and the manifest matched byte for byte. All 32 site files matched the deployment. |
| Independent V1.0 | The original viewer loaded all 21 workbooks in its own environment. The index, layout and dependency endpoints returned HTTP 200 in the Flask test client. All labels, coordinate bytes and Z limits matched the web data. |

Earlier local tests used the NVIDIA GeForce RTX 5080 via Direct3D 11. Additional checks at 320, 390 and 1,366 CSS pixels wide included resizing with an active filter and emulated touch selection. Physical mobile devices and non-Chromium engines remain untested.

## Windows setup and retesting

Run commands in PowerShell from the project root. Both project environments passed `pip check` with 64-bit Python 3.12.14. For a fresh checkout, use the Windows Python launcher or substitute the path to Python 3.12 for `py -3.12`.

### Web tools

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r web/requirements.txt
$env:PLAYWRIGHT_BROWSERS_PATH = Join-Path $PWD '.venv\browsers'
.\.venv\Scripts\python.exe -m playwright install --only-shell chromium
```

To check the export and test the site locally, use the following commands. The last command requires installed Microsoft Edge.

```powershell
$env:PLAYWRIGHT_BROWSERS_PATH = Join-Path $PWD '.venv\browsers'
.\.venv\Scripts\python.exe -X utf8 -m web.export --check
.\.venv\Scripts\python.exe -X utf8 -m web.tests
.\.venv\Scripts\python.exe -X utf8 -m web.tests --edge
```

### Published V1.0

Keep the original [README](README.md), script and 21 Excel files byte-identical at their published paths. The original README lists the five packages without versions. These are the versions verified locally. On a fresh checkout, run the first two commands once. The last command starts the viewer on port 8050.

```powershell
py -3.12 -m venv .venv-v1_0
.\.venv-v1_0\Scripts\python.exe -m pip install dash==4.5.2 plotly==7.2.0 pandas==3.1.2 numpy==2.5.5 openpyxl==3.1.5
.\.venv-v1_0\Scripts\python.exe -X utf8 .\NucleiPocketViewer3D-V1.0.py
```

## Preservation

- The original export was `NucleiPocketViewer3D-V1.1-complete.zip` (SHA-256 `09492390aa63db558b31f6b5e548313a9953d84bac32af011808c469e35e8db3`). All 34 extracted files matched the archive before local setup changes.
- Fetched [BugCube/NucleiPocketViewer3D at 3859a24](https://github.com/BugCube/NucleiPocketViewer3D/tree/3859a24d526f44fd37a8485f1cba45a3e27f405d) without checking out files. Compared every path and raw Git blob against disk. The root script, original `README.md` and 21 `data/*.xlsx` files matched exactly (23 files, 2,061,800 bytes). Keep these paths and contents unchanged for the Scientific Data publication.
- GitHub confirms the published release is immutable. Its annotated `v1.0` tag points to `3859a24d526f44fd37a8485f1cba45a3e27f405d`. Both the [attached ZIP](https://github.com/BugCube/NucleiPocketViewer3D/releases/download/v1.0/NucleiPocketViewer3D-V1.0.zip) and GitHub's generated source ZIP were downloaded and verified against all 23 original files. The attached ZIP has SHA-256 `420922a06beb61ca20963acfcc814b30c255afa77b22f10e9e990691ba933243`. The repository setting for future releases was restored to its previous value.

## Git workflow and next steps

1. Check the working tree and this handover first. Keep feature work on `development/web` and preserve the original V1.0 files.
2. Extend coverage to physical mobile devices, trackpads and non-Chromium browsers. Plotly's live camera accessor is internal, so repeat the browser tests before library upgrades.
3. Pushing `development/web` does not update the public site. For an approved deployment, verify the export and browser tests, then copy only the reviewed `web/site/` contents to the root of `gh-pages`. Retain `.nojekyll` and commit on top of the previous deployment. After pushing `gh-pages`, check the build, compare the public files with the source commit, rerun the live browser checks and record both commits here. Keep merges into `main` pending explicit approval.
