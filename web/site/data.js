// Both import paths end here. The cached source arrays are never filtered in place.
export function validate(data, expectedRows) {
    const { names, x, y, z } = data;
    if (![names, x, y, z].every(Array.isArray) || !names.length ||
        [x, y, z].some(axis => axis.length !== names.length) ||
        (expectedRows !== undefined && expectedRows !== names.length)) {
        throw new Error("Expected one name and three coordinates per row.");
    }
    let cmin = Infinity;
    let cmax = -Infinity;
    for (let i = 0; i < names.length; i++) {
        if (typeof names[i] !== "string" || !Number.isFinite(x[i]) ||
            !Number.isFinite(y[i]) || !Number.isFinite(z[i])) {
            throw new Error("Invalid name or coordinate in row " + (i + 2) + ".");
        }
        cmin = Math.min(cmin, z[i]);
        cmax = Math.max(cmax, z[i]);
    }
    return { names, x, y, z, cmin, cmax };
}

export async function publishedData(item) {
    const response = await fetch("./data/" + encodeURIComponent(item.file));
    if (!response.ok) throw new Error("Could not load this dataset. Select it again to retry.");
    const bytes = await response.arrayBuffer();
    const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
    const hash = Array.from(digest, b => b.toString(16).padStart(2, "0")).join("");
    if (hash !== item.sha256) {
        throw new Error("The dataset checksum does not match the catalog. Please reload.");
    }
    return validate(JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(bytes)), item.rows);
}

export function trace(data, filters, style) {
    const { names, x, y, z, cmin, cmax } = data;
    let points = { customdata: names, x, y, z };
    if (filters.length) {
        points = { customdata: [], x: [], y: [], z: [] };
        for (let i = 0; i < names.length; i++) {
            const visible = filters.every(({ axis, positive, midpoint }) =>
                positive ? data[axis][i] >= midpoint : data[axis][i] < midpoint
            );
            if (visible) {
                points.customdata.push(names[i]);
                points.x.push(x[i]);
                points.y.push(y[i]);
                points.z.push(z[i]);
            }
        }
        if (!points.x.length) {
            // V1.0 and V1.1 show a hoverable placeholder for an empty intersection.
            points = { customdata: ["(no nuclei visible)"], x: [0], y: [0], z: [0] };
        }
    }
    return {
        ...style, ...points,
        marker: { ...style.marker, color: points.z, cmin, cmax },
    };
}
