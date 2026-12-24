// The text box searches filenames. Only a confirmed choice switches the plot.
export function datasetPicker(input, list, items, onSelect) {
    let selected;
    let matches;
    let active;

    function close() {
        list.hidden = true;
        input.value = selected?.name ?? "";
        input.title = input.value;
        input.scrollLeft = 0;
        input.setAttribute("aria-expanded", "false");
        input.removeAttribute("aria-activedescendant");
    }

    function choose(item) {
        selected = item;
        close();
        onSelect(item);
    }

    function highlight(index) {
        list.children[active]?.classList.remove("highlight");
        active = index;
        if (index < 0) {
            input.removeAttribute("aria-activedescendant");
            return;
        }
        const option = list.children[index];
        option.classList.add("highlight");
        input.setAttribute("aria-activedescendant", option.id);
        option.scrollIntoView({ block: "nearest" });
    }

    function open(query) {
        const text = query.trim().toLowerCase();
        matches = items.filter(item => item.name.toLowerCase().includes(text));
        list.replaceChildren();
        for (const [i, item] of matches.entries()) {
            const option = document.createElement("li");
            option.textContent = item.name;
            option.id = "dataset-" + i;
            option.setAttribute("role", "option");
            option.setAttribute("aria-selected", String(item === selected));
            option.addEventListener("click", () => choose(item));
            list.append(option);
        }
        if (!matches.length) {
            const empty = document.createElement("li");
            empty.textContent = "No matching datasets";
            list.append(empty);
        }
        list.hidden = false;
        input.setAttribute("aria-expanded", "true");
        highlight(matches.length ? Math.max(0, matches.indexOf(selected)) : -1);
    }

    function showAll() {
        input.select();
        open("");
    }

    list.addEventListener("mousedown", event => event.preventDefault());
    input.addEventListener("blur", close);
    input.addEventListener("click", () => {
        if (list.hidden) showAll();
        else close();
    });
    input.addEventListener("focus", () => input.select());
    input.addEventListener("input", () => open(input.value));
    input.addEventListener("keydown", event => {
        if (event.key === "Escape") {
            close();
        } else if (event.key === "Enter") {
            if (list.hidden) showAll();
            else if (active >= 0) choose(matches[active]);
        } else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
            event.preventDefault();
            if (list.hidden) showAll();
            else if (matches.length) {
                const step = event.key === "ArrowDown" ? 1 : -1;
                highlight((active + step + matches.length) % matches.length);
            }
        }
    });
    input.disabled = false;
    return choose;
}
