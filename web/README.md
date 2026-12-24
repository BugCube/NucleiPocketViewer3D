# NucleiPocketViewer3D in the browser

[Open the live viewer](https://bugcube.github.io/NucleiPocketViewer3D/). No installation is required.

The viewer runs in a WebGL-enabled browser and includes all 21 [published workbooks](../data/) as lossless JSON exports. Rendering, file parsing, filtering and camera updates happen on the device.

## Local preview

On the prepared Windows PC, double-click [Start-Web.cmd](../Start-Web.cmd). The console shows the local URL and opens the default browser. Keep it open during testing and press Ctrl+C in the console to stop it. The default is [http://127.0.0.1:8080/](http://127.0.0.1:8080/). If the port is occupied, the launcher selects an available port.

On another machine, serve the contents of [site/](site/) from localhost or HTTPS. For example, from the project root with Python 3 installed, run

```sh
python web/serve.py
```

The preview helper uses only the Python standard library to serve static files. Any compatible static server can replace it. Opening `index.html` directly with a file URL prevents browsers from loading the JavaScript modules and datasets. There is no Dash process, application API, CDN or package installation for website visitors.

## Using the viewer

- Search by any part of the workbook name, such as `DS0002`. Select a result with the mouse or use the arrow keys and Enter.
- Scroll over the plot to zoom. Left-drag to rotate and right-drag to pan. Hover over a point for its name and coordinates.
- Green filters are active and combine by intersection. The X, Y and Z midpoints are 300, 550 and 300. X Left, Y Top and Z Front include the midpoint. The opposite filters exclude it. An empty selection shows the V1.1 placeholder at the origin. It represents no observation.
- Filters preserve the live camera and the full workbook's Z color limits. A view button restores the chosen camera, including on repeated clicks. A new dataset clears filters and restores Ven View.
- **Open Excel File** reads an `.xlsx` file on this device. The first worksheet should start with a header row followed by name, X, Y and Z in columns A through D. Extra columns are ignored. Use text labels and finite numeric coordinates in the same coordinate system as the published workbooks. A missing name displays as `(unnamed)`.
- Local files appear in the list with a **Local** prefix. Opening another local file with the same name replaces that entry. Reloading clears local entries. There is no upload or persistent storage. Formulas use saved values and are never recalculated. Export formulas as values if the workbook does not contain current cached results. Invalid data clears the plot. Choose another dataset to continue.

## Scientific reference and reproducibility

The 21 [published Excel workbooks](../data/) remain the reference. The static site contains one lossless JSON export per workbook and a [catalog](site/data/manifest.json) with filenames, row counts, source hashes and JSON hashes. The browser loads datasets on demand, checks SHA-256, verifies that the columns are complete and finite, then caches the results for this tab. The only display rounding is in the hover text.

From the project root in the [web test environment](../PROJECT_STATUS.md#windows-setup-and-retesting), use

```sh
python -m web.export --check
python -m web.tests
python -m web.tests --edge
```

The last command uses Microsoft Edge if installed. With a project-local Playwright installation, set `PLAYWRIGHT_BROWSERS_PATH` as described in the handover. Run `python -m web.export` to regenerate the JSON. The exporter checks the published filenames and bytes against the `v1.0` baseline, then reads columns A through D with openpyxl. [viewer.json](viewer.json) supplies the Plotly layout, styles, presets and filter definitions. Edit this source and regenerate the manifest when changing the defaults.

The [browser tests](tests.py) use a temporary loopback server and a subdirectory URL. They compare both the JSON plots and local Excel imports against the original workbooks, including row order, labels and the exact 64-bit coordinates. They exercise all 1,344 filter combinations, error recovery, delayed responses and camera controls. Rerun them before upgrading Plotly because the camera accessor is internal.

## Distribution

GitHub Pages serves the root of [gh-pages](https://github.com/BugCube/NucleiPocketViewer3D/tree/gh-pages). Each deployment copies the contents of [web/site/](site/) from a reviewed commit and adds an empty `.nojekyll` file. Pushing changes to `development/web` alone leaves the live site unchanged. See [PROJECT_STATUS.md](../PROJECT_STATUS.md) for the deployed commit and verification results.

All site paths are relative. The two libraries are bundled unmodified with their licenses.

| Library | Source and license | SHA-256 of bundled script |
| --- | --- | --- |
| Plotly.js 4.1.1 | [plotly.js-dist-min](https://www.npmjs.com/package/plotly.js-dist-min/v/4.1.1) · [MIT](site/vendor/plotly-4.1.1-LICENSE.txt) | `3b6e15d45dbb7fca5bd2094291e961ddc5472cd887009e6009a56dab668d721f` |
| SheetJS CE 0.20.3 | [Official browser bundle](https://cdn.sheetjs.com/xlsx-0.20.3/package/dist/xlsx.full.min.js) · [Apache 2.0](site/vendor/sheetjs-0.20.3-LICENSE.txt) | `cc015130aa8521e7f088f88898eba949ccdcbfb38df0bd129b44b7273c3a6f41` |
