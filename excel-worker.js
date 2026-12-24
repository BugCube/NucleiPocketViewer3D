// A file stays in this worker. Read only the first sheet and use cached cell values.
importScripts("./vendor/xlsx-0.20.3.min.js");

const missing = new Set([
    "", "#N/A", "#N/A N/A", "#NA", "-1.#IND", "-1.#QNAN", "-NaN", "-nan", "1.#IND",
    "1.#QNAN", "<NA>", "N/A", "NA", "NULL", "NaN", "None", "n/a", "nan", "null",
]);

function label(cell) {
    if (cell?.v == null || cell.t === "e" || missing.has(cell.v)) return "(unnamed)";
    return String(cell.v);
}

function number(cell, row, axis) {
    let value = cell?.v;
    if (typeof value === "string" && /^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?$/i.test(value.trim())) {
        value = Number(value);
    }
    if (cell?.t === "e" || !Number.isFinite(value)) {
        throw new Error("Row " + row + " needs a finite " + axis + " coordinate.");
    }
    return value;
}

function read(bytes) {
    if (bytes[0] !== 0x50 || bytes[1] !== 0x4b) throw new Error("Expected an Excel .xlsx workbook.");
    let sheet;
    try {
        const book = XLSX.read(bytes, {
            type: "array", sheets: 0, dense: true, nodim: true,
            cellHTML: false, cellText: false, cellDates: true,
        });
        sheet = book.Sheets[book.SheetNames[0]];
    } catch {
        throw new Error("Could not read the Excel workbook.");
    }
    const rows = sheet?.["!data"] ?? [];
    let last = rows.length - 1;
    while (last > 0 && !rows[last]?.some(cell => cell?.v != null && cell.v !== "")) last--;
    if (last < 1) throw new Error("Expected a header followed by rows of names and X, Y, Z coordinates.");

    const data = { names: [], x: [], y: [], z: [] };
    for (let i = 1; i <= last; i++) {
        const row = rows[i] ?? [];
        data.names.push(label(row[0]));
        data.x.push(number(row[1], i + 1, "X"));
        data.y.push(number(row[2], i + 1, "Y"));
        data.z.push(number(row[3], i + 1, "Z"));
    }
    return data;
}

self.onmessage = async ({ data: file }) => {
    try {
        const bytes = new Uint8Array(await file.arrayBuffer());
        self.postMessage({ data: read(bytes) });
    } catch (error) {
        self.postMessage({ error: error.message });
    }
};
