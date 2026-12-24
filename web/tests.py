"""Exercise the static site against the published workbooks with python -m web.tests [--edge]."""

import argparse
from array import array
from contextlib import ExitStack
from io import BytesIO
from itertools import pairwise
import json
import math
import os
import threading

from openpyxl import Workbook
from playwright.sync_api import sync_playwright

from .export import generate, published_workbooks, read_coordinates
from .serve import SITE, server

# Independent expectations for the published coordinate system and control order.
MIDPOINTS = {"x": 300, "y": 550, "z": 300}
FILTERS = [f"filter-{axis}-{side}" for axis in "xyz" for side in ("pos", "neg")]
VIEWS = ["view-z-neg", "view-x-neg", "view-z-pos", "view-x-pos", "view-y-pos", "view-y-neg"]
DEFAULT = "view-z-neg"


def camera(view):
    _, axis, direction = view.split("-")
    eye = dict.fromkeys("xyz", 0)
    eye[axis] = 3 if direction == "pos" else -3
    return {
        "projection": {"type": "perspective"},
        "eye": eye,
        "up": {"x": 0, "y": 0, "z": 1} if axis == "y" else {"x": 0, "y": 1, "z": 0},
        "center": dict.fromkeys("xyz", 0),
    }


def expected_selection(data, active):
    indices = range(len(data["names"]))
    for key in active:
        _, axis, side = key.split("-")
        values = data[axis]
        indices = [i for i in indices if (values[i] >= MIDPOINTS[axis]) == (side == "pos")]
    if not indices:
        return [["(no nuclei visible)"], [0], [0], [0]]
    return [[data[key][i] for i in indices] for key in ("names", "x", "y", "z")]


def ready(page):
    page.wait_for_selector('#nuclei-plot[aria-busy="false"]', state="attached", timeout=15000)
    assert not page.locator("#error").inner_text(), page.locator("#error").inner_text()


def select(page, name):
    page.locator("#nuclei-file-dropdown").click()
    page.get_by_role("option", name=name, exact=True).click()
    ready(page)


def read_plot(page):
    # Compare Plotly's actual trace, not just the input to Plotly.react.
    return json.loads(page.evaluate("""() => {
        const t = document.querySelector('#nuclei-plot')._fullData[0];
        return JSON.stringify([t.customdata, ...[t.x, t.y, t.z, t.marker.color].map(v => Array.from(v)),
            t.marker.cmin, t.marker.cmax]);
    }"""))


def compare_trace(page, expected):
    names, x, y, z, colors, low, high = read_plot(page)
    assert names == expected["names"]
    for axis, values in zip("xyz", (x, y, z)):
        assert array("d", values).tobytes() == array("d", expected[axis]).tobytes(), axis
    assert colors == z
    assert (low, high) == (min(expected["z"]), max(expected["z"]))


def compare_style(page, model):
    settings = page.evaluate("""() => {
        const plot = document.querySelector('#nuclei-plot');
        const scene = plot._fullLayout.scene;
        const {marker, hovertemplate} = plot._fullData[0];
        const {size, opacity, colorscale, showscale, line} = marker;
        return {
            axes: ['xaxis', 'yaxis', 'zaxis'].map(key => plot.layout.scene[key].range),
            bounds: ['xaxis', 'yaxis', 'zaxis'].map(key => scene[key].range),
            ratio: scene.aspectratio, mode: scene.aspectmode, hovertemplate,
            marker: {size, opacity, colorscale, showscale, line: {color: line.color, width: line.width}},
        };
    }""")
    scene = model["layout"]["scene"]
    assert settings["axes"] == [[2 * mid, 0] for mid in MIDPOINTS.values()]
    assert settings["axes"] == [scene[a + "axis"]["range"] for a in "xyz"]
    # Plotly stores sorted bounds internally even for the three reversed axes.
    assert settings["bounds"] == [sorted(axis) for axis in settings["axes"]]
    assert settings["ratio"] == scene["aspectratio"]
    assert settings["mode"] == "manual"
    assert settings["hovertemplate"] == model["trace"]["hovertemplate"]
    assert settings["marker"] == model["trace"]["marker"]


def compare_masks(page, model, expected):
    # Run the production JS trace builder in the browser. The camera test exercises
    # actual control clicks separately, avoiding 1,344 expensive WebGL redraws.
    results = page.evaluate("""async ({filters, trace: style}) => {
        const {trace, validate} = await import('./data.js');
        const t = document.querySelector('#nuclei-plot')._fullData[0];
        const d = validate({names: t.customdata, x: t.x, y: t.y, z: t.z});
        const combinations = [];
        for (let mask = 0; mask < 64; mask++) {
            const active = filters.filter((_, i) => mask & (1 << i));
            const p = trace(d, active, style);
            if (p.marker.color !== p.z || p.marker.cmin !== d.cmin || p.marker.cmax !== d.cmax)
                throw Error("The filter changed the color mapping");
            combinations.push([p.customdata, p.x, p.y, p.z]);
        }
        return JSON.stringify(combinations);
    }""", {"filters": model["filters"], "trace": model["trace"]})
    for mask, columns in enumerate(json.loads(results)):
        active = [key for i, key in enumerate(FILTERS) if mask & (1 << i)]
        assert columns == expected_selection(expected, active), active


def check_data(page, url, requests, files, reference):
    page.goto(url)
    ready(page)
    model = json.loads((SITE / "data/manifest.json").read_bytes())
    assert len(files) == len(model["datasets"]) == 21
    assert [item["name"] for item in model["datasets"]] == list(files)
    assert [item["id"] for item in model["filters"]] == FILTERS
    assert [item["id"] for item in model["views"]] == VIEWS
    assert model["defaultView"] == DEFAULT
    for view in model["views"]:
        assert view["camera"] == camera(view["id"])
    assert model["layout"]["scene"]["camera"] == camera(DEFAULT)
    assert page.evaluate("Plotly.version") == "4.1.1"
    compare_style(page, model)
    assert sum(r.endswith(".json") for r in requests) == 2  # catalog plus first dataset
    assert not any("xlsx-" in r for r in requests)
    rows = 0
    for i, (name, expected) in enumerate(reference.items()):
        if i:
            select(page, name)
        compare_trace(page, expected)
        compare_masks(page, model, expected)
        rows += len(expected["names"])
    print(f"PASS static JSON and all {len(files)*64} filter combinations for {rows} rows")

    before = len(requests)
    first = next(iter(files))
    select(page, first)
    assert len(requests) == before, "A cached dataset was fetched again"
    for i, path in enumerate(files.values()):
        if i == 0:
            with page.expect_file_chooser() as chooser:
                page.get_by_role("button", name="Open Excel File").click()
            chooser.value.set_files(path)
        else:
            page.locator("#workbook").set_input_files(path)
        ready(page)
        assert page.locator("#nuclei-file-dropdown").input_value() == "Local · " + path.name
        compare_trace(page, reference[path.name])
    assert all(r.endswith(("/excel-worker.js", "/vendor/xlsx-0.20.3.min.js")) for r in requests[before:])
    print(f"PASS local Excel import for all {len(files)} workbooks and {rows*3} coordinates")


def workbook(rows):
    book = Workbook()
    for row in rows:
        book.active.append(row)
    buffer = BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def check_errors(page):
    header = ["Name", "X", "Y", "Z"]
    file = page.locator("#workbook")
    for content in (
        b"invalid", workbook([]), workbook([header]), workbook([header, ["a", 1, 2]]),
        workbook([header, ["a", 2, "bad", 1]]), workbook([header, ["a", 1, "", 3]]),
    ):
        file.set_input_files({"name": "invalid.xlsx", "mimeType": "application/octet-stream", "buffer": content})
        page.wait_for_selector("#error:not(:empty)")
        assert page.locator("#nuclei-plot").is_hidden()
        assert page.evaluate("!document.querySelector('#nuclei-plot').data?.length")
        assert page.locator("#view-z-neg").is_disabled()

    example = workbook([header, [None, 300, 550, 300, "ignored"], ["Ä β", 299.9, 549, 299]])
    file.set_input_files({"name": "test.xlsx", "mimeType": "application/octet-stream", "buffer": example})
    ready(page)
    assert read_plot(page)[0] == ["(unnamed)", "Ä β"]
    for axis in "xyz":
        page.locator(f"#filter-{axis}-pos").click()
    assert read_plot(page)[0] == ["(unnamed)"]
    page.locator("#filter-z-neg").click()
    assert read_plot(page)[:4] == [["(no nuclei visible)"], [0], [0], [0]]
    picker = page.locator("#nuclei-file-dropdown")
    picker.fill("DS0011")
    picker.press("Enter")
    ready(page)
    assert "DS0011" in picker.input_value()
    assert page.locator('[aria-pressed="true"]').count() == 0
    print("PASS errors, trace clearing, recovery, midpoint boundaries and empty selections")


def check_integrity(page, url, files, reference):
    page.goto(url)
    ready(page)
    first, second, third, *_ = files.values()
    pattern = "**/" + second.with_suffix(".json").name
    content = (SITE / "data" / second.with_suffix(".json").name).read_bytes()
    page.route(pattern, lambda route: route.fulfill(body=content + b" "), times=1)
    picker = page.locator("#nuclei-file-dropdown")
    picker.click()
    page.get_by_role("option", name=second.name, exact=True).click()
    page.wait_for_selector("#error:not(:empty)")
    assert "checksum" in page.locator("#error").inner_text()
    assert page.locator("#nuclei-plot").is_hidden()
    select(page, first.name)
    compare_trace(page, reference[first.name])

    # Hold the older response until a different workbook is already on screen.
    pending = []
    page.route(pattern, lambda route: pending.append(route), times=1)
    picker.click()
    page.get_by_role("option", name=second.name, exact=True).click()
    select(page, third.name)
    assert len(pending) == 1
    with page.expect_event("requestfinished", predicate=lambda r: r.url.endswith(second.stem + ".json")):
        pending[0].fulfill(body=content)
    page.wait_for_timeout(150)
    assert picker.input_value() == third.name
    compare_trace(page, reference[third.name])
    select(page, second.name)
    compare_trace(page, reference[second.name])
    print("PASS checksum mismatch, retry and out-of-order dataset responses")


def check_camera(page, url, reference):
    page.goto(url)
    page.wait_for_selector(".gl-container canvas")
    page.wait_for_timeout(1500)
    page.evaluate("""() => {
        window.g = document.querySelector('.js-plotly-plot');
        window.live = () => g._fullLayout.scene._scene.getCamera();
        window.draws = 0;
        window.reacts = 0;
        const react = Plotly.react;
        Plotly.react = function(...args) {
            reacts++;
            return react.apply(this, args);
        };
        window.lost = 0;
        g.on('plotly_afterplot', () => draws++);
        document.addEventListener('webglcontextlost', () => lost++, true);
    }""")

    def snapshot(name):
        if directory := os.getenv("VIEWER_SCREENSHOTS"):
            page.screenshot(path=f"{directory}/{name}.png")

    def current():
        return page.evaluate("live()")

    def verify(expected):
        actual = current()
        for key in ["eye", "up", "center"]:
            for axis in "xyz":
                assert math.isclose(actual[key][axis], expected[key][axis], abs_tol=1e-6), (actual, expected)

    def click(selector):
        rev = page.evaluate("g.layout.scene.uirevision")
        selector.click()
        page.wait_for_function("old => g.layout.scene.uirevision !== old", arg=rev, timeout=10000)
        page.wait_for_timeout(300)

    def zoom(delta, count):
        page.mouse.move(600, 520)
        renders = page.evaluate("reacts")
        distances = []
        for _ in range(count):
            page.mouse.wheel(0, delta)
            page.wait_for_timeout(100)
            distances.append(math.hypot(*current()["eye"].values()))
        page.wait_for_timeout(500)
        distances.append(math.hypot(*current()["eye"].values()))
        sign = 1 if delta > 0 else -1
        assert all((b - a) * sign >= -1e-6 for a, b in pairwise(distances)), distances
        assert abs(distances[-1] - distances[0]) > 0.02, distances
        assert page.evaluate("reacts") == renders
        print("zoom", count, distances[-1])

    verify(camera(DEFAULT))
    snapshot("initial")
    zoom(-60, 10)
    saved = current()
    click(page.locator("#filter-x-pos"))
    verify(saved)
    snapshot("zoomed-filter")
    zoom(60, 8)
    for button, key in [("left", "up"), ("right", "center")]:
        old = current()
        page.mouse.move(590, 530)
        page.mouse.down(button=button)
        page.mouse.move(680, 590, steps=6)
        page.mouse.up(button=button)
        page.wait_for_timeout(600)
        assert old[key] != current()[key]
    saved = current()
    click(page.locator("#filter-x-pos"))
    verify(saved)
    snapshot("rotated-panned")
    initial = next(iter(reference.values()))
    for key in FILTERS:
        for active in ([key], []):
            click(page.locator("#" + key))
            verify(saved)
            points = page.evaluate("['x','y','z'].map(k => Array.from(g._fullData[0][k]))")
            assert points == expected_selection(initial, active)[1:]
    print("filters passed")
    for key in VIEWS:
        click(page.locator("#" + key))
        verify(camera(key))
    zoom(-40, 4)
    click(page.locator("#view-y-neg"))
    verify(camera("view-y-neg"))
    click(page.locator("#filter-z-neg"))
    names = list(reference)
    for name in names[1:] + names[:1]:
        page.locator("#nuclei-file-dropdown").click()
        click(page.get_by_role("option", name=name, exact=True))
        verify(camera(DEFAULT))
        assert not page.locator("#error").inner_text()
        assert page.evaluate("g._fullData[0].x.length") == len(reference[name]["names"])
        assert page.locator('[aria-pressed="true"]').count() == 0
    zoom(-40, 6)
    zoom(40, 6)
    # Fast wheel bursts with no delay between inputs.
    renders = page.evaluate("reacts")
    for delta in (-20, 20, -20, 20):
        start = abs(current()["eye"]["z"])
        for _ in range(12):
            page.mouse.wheel(0, delta)
        page.wait_for_timeout(650)
        settled = current()
        assert (abs(settled["eye"]["z"]) - start) * delta > 0
        page.wait_for_timeout(300)
        verify(settled)
    assert page.evaluate("reacts") == renders
    assert not page.evaluate("lost")

    print("PASS 82 wheel events, drags, filters, presets and 21 dataset switches,", page.evaluate("draws"), "draws")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--edge", action="store_true", help="Use installed Microsoft Edge")
    args = parser.parse_args()
    for filename, raw in generate().items():
        assert (SITE / "data" / filename).read_bytes() == raw, filename
    files = {path.name: path for path in published_workbooks()}
    reference = {name: read_coordinates(path) for name, path in files.items()}
    # Serve below a subdirectory, like a GitHub Pages project site.
    with server(directory=SITE.parent) as httpd, ExitStack() as cleanup, sync_playwright() as pw:
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        cleanup.callback(httpd.shutdown)
        url = f"http://127.0.0.1:{httpd.server_port}/site/"
        options = {"channel": "msedge"} if args.edge else {"args": ["--enable-unsafe-swiftshader"]}
        with pw.chromium.launch(**options) as browser:
            print("Browser", browser.version)
            context = browser.new_context(viewport={"width": 1200, "height": 1050})
            requests, errors = [], []
            context.on("request", lambda r: requests.append(r.method + " " + r.url))
            context.on("weberror", lambda e: errors.append(str(e.error)))
            context.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            page = context.new_page()
            check_data(page, url, requests, files, reference)
            check_errors(page)
            check_integrity(page, url, files, reference)
            page.close()
            check_camera(context.new_page(), url, reference)
            assert all(r.startswith("GET " + url) for r in requests), requests
            assert not errors, errors
            print("PASS all requests were local static GETs")


if __name__ == "__main__":
    main()
