const DEFAULT_CUSTOM_COLOR = "#ffdf20";
const DEFAULT_SELECTED_COLOR = "#f9a8d4";

function isHexColor(value) {
    return typeof value === "string" && /^#[0-9a-f]{6}$/i.test(value);
}

export function loadBookInk(storage, bookId) {
    try {
        const saved = JSON.parse(storage.getItem(`book-ink:${bookId}`) || "{}");
        return {
            strokes: Array.isArray(saved.strokes)
                ? saved.strokes.filter(stroke => stroke && typeof stroke.d === "string" && isHexColor(stroke.color))
                : [],
            customColor: isHexColor(saved.customColor)
                ? saved.customColor
                : DEFAULT_CUSTOM_COLOR,
            selectedColor: isHexColor(saved.selectedColor)
                ? saved.selectedColor
                : DEFAULT_SELECTED_COLOR,
        };
    } catch {
        return {
            strokes: [],
            customColor: DEFAULT_CUSTOM_COLOR,
            selectedColor: DEFAULT_SELECTED_COLOR,
        };
    }
}

export function saveBookInk(storage, bookId, state) {
    try {
        storage.setItem(`book-ink:${bookId}`, JSON.stringify(state));
    } catch (error) {
        console.warn("Could not save highlights", error);
    }
}
