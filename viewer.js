import { publishedData, trace, validate } from "./data.js";
import { datasetPicker } from "./picker.js";

const plot = document.querySelector("#nuclei-plot");
const error = document.querySelector("#error");
const status = document.querySelector("#status");
const picker = document.querySelector("#nuclei-file-dropdown");
const fileInput = document.querySelector("#workbook");
const openFile = document.querySelector("#open-excel");
const controls = document.querySelectorAll(".buttons");
const config = { displayModeBar: false, scrollZoom: true, responsive: true };

function readLocal(file) {
    return new Promise((resolve, reject) => {
        if (!/\.xlsx$/i.test(file.name)) throw new Error("Choose an Excel .xlsx workbook.");
        const worker = new Worker(new URL("./excel-worker.js", import.meta.url));
        worker.onmessage = ({ data }) => {
            worker.terminate();
            if (data.error) reject(new Error(data.error));
            else resolve(data.data);
        };
        worker.onerror = () => {
            worker.terminate();
            reject(new Error("Could not start the Excel reader. Reload the page and try again."));
        };
        worker.postMessage(file);
    }).then(data => validate(data));
}

function enableControls(enabled) {
    for (const row of controls) {
        for (const button of row.children) button.disabled = !enabled;
    }
}

function showError(message) {
    status.textContent = "";
    error.textContent = message;
    enableControls(false);
    if (plot.data) Plotly.purge(plot);
    plot.hidden = true;
    plot.setAttribute("aria-busy", "false");
}

function start(model) {
    let dataset;
    let selection = 0;
    let revision = 0;
    let drawing = Promise.resolve();
    const active = new Set();
    const defaultView = model.views.find(view => view.id === model.defaultView);
    const narrow = matchMedia("(max-width: 550px)");

    function draw(view) {
        const request = selection;
        const filters = [...active];
        // Serialize Plotly updates. Skip queued work for a dataset that has been replaced.
        drawing = drawing.then(async () => {
            if (request !== selection || !dataset) return;
            const layout = structuredClone(model.layout);
            const scene = plot._fullLayout?.scene;
            // Plotly can finish zooming after its last relayout event. As in V1.1,
            // read the live camera for filters and override it only for deliberate resets.
            const camera = view?.camera ?? scene?._scene?.getCamera?.() ??
                scene?.camera ?? layout.scene.camera;
            layout.scene.camera = structuredClone(camera);
            layout.scene.uirevision = String(++revision);
            // Thin tick labels on small plots without changing any ranges or points.
            if (narrow.matches) {
                for (const axis of ["xaxis", "yaxis", "zaxis"]) layout.scene[axis].nticks = 4;
            }
            delete layout.width;
            delete layout.height;
            layout.autosize = true;
            const points = trace(dataset, filters, model.trace);
            await Plotly.react(plot, [points], layout, config);
        }).catch(reason => {
            if (request !== selection) return;
            dataset = null;
            console.error(reason);
            showError("Could not render the 3D plot. Check that WebGL is available and reload.");
        });
        return drawing;
    }

    async function select(item) {
        const request = ++selection;
        dataset = null;
        active.clear();
        for (const button of document.querySelectorAll("[aria-pressed]")) {
            button.setAttribute("aria-pressed", "false");
        }
        enableControls(false);
        error.textContent = "";
        status.textContent = item.local ? "Reading Excel file…" : "Loading dataset…";
        plot.hidden = false;
        plot.setAttribute("aria-busy", "true");
        try {
            item.pending ??= item.local ? readLocal(item.local) : publishedData(item);
            const result = await item.pending;
            if (request !== selection) return;
            dataset = result;
        } catch (reason) {
            item.pending = null;
            if (request === selection) showError("Cannot display this dataset. " + reason.message);
            return;
        }
        await draw(defaultView);
        if (request !== selection || !dataset) return;
        status.textContent = "";
        plot.setAttribute("aria-busy", "false");
        enableControls(true);
    }

    for (const view of model.views) {
        addButton("view", view, () => draw(view));
    }
    for (const filter of model.filters) {
        const button = addButton("filter", filter, () => {
            if (active.has(filter)) active.delete(filter);
            else active.add(filter);
            button.setAttribute("aria-pressed", String(active.has(filter)));
            draw();
        });
        button.setAttribute("aria-pressed", "false");
    }

    narrow.addEventListener("change", () => {
        if (dataset) draw();
    });
    const items = model.datasets;
    const choose = datasetPicker(picker, document.querySelector("#datasets"), items, select);
    openFile.disabled = false;
    openFile.addEventListener("click", () => fileInput.click());
    fileInput.addEventListener("change", () => {
        const file = fileInput.files[0];
        if (!file) return;
        fileInput.value = "";
        const item = { name: "Local · " + file.name, local: file };
        const index = items.findIndex(old => old.local && old.name === item.name);
        if (index < 0) items.push(item);
        else items[index] = item;
        choose(item);
    });
    choose(items[0]);
}

function addButton(group, item, action) {
    const button = document.createElement("button");
    button.type = "button";
    button.id = item.id;
    button.textContent = item.label;
    button.addEventListener("click", action);
    document.querySelector("#" + group + "-button-row").append(button);
    return button;
}

try {
    if (!window.Plotly) throw new Error("The Plotly library did not load. Reload the page.");
    if (!window.crypto?.subtle) throw new Error("Open this viewer via HTTPS or localhost to verify the datasets.");
    const response = await fetch("./data/manifest.json");
    if (!response.ok) throw new Error("Could not load the dataset catalog. Reload the page.");
    start(await response.json());
} catch (reason) {
    showError(reason.message);
}
