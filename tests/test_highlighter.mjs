import test from "node:test";
import assert from "node:assert/strict";
import { loadBookInk, saveBookInk } from "../app/static/js/highlighter-storage.js";

function fakeStorage() {
    const values = new Map();

    return {
        getItem: key => values.get(key) ?? null,
        setItem: (key, value) => values.set(key, String(value)),
    };
}

test("saves and restores highlights and colors", () => {
    const storage = fakeStorage();
    const state = {
        strokes: [{
            d: "M 10 10 L 20 20",
            color: "#f9a8d4"
        }],
        customColor: "#ffdf20",
        selectedColor: "#f9a8d4",
    };

    saveBookInk(storage, 42, state);

    assert.deepEqual(loadBookInk(storage, 42), state);
});

test("keeps each book's highlights separate", () => {
    const storage = fakeStorage();

    saveBookInk(storage, 42, {
        strokes: [{
            d: "M 1 1 L 2 2",
            color: "#f9a8d4"
        }],
        customColor: "#ffdf20",
        selectedColor: "#f9a8d4",
    });

    assert.equal(loadBookInk(storage, 42).strokes.length, 1);
    assert.equal(loadBookInk(storage, 43).strokes.length, 0);
});

test("stores erase-all as an empty stroke list", () => {
    const storage = fakeStorage();

    saveBookInk(storage, 42, {
        strokes: [],
        customColor: "#ffdf20",
        selectedColor: "#f9a8d4",
    });

    assert.deepEqual(loadBookInk(storage, 42).strokes, []);
});