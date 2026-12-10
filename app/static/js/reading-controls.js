// Reading page: the device's buttons and encoder scroll the text.
// Actions come from device-keys.js (see hardware/keymap.md).
(function () {
  "use strict";

  // The page scrolls either inside <main> or as a whole; use whichever does.
  function scroller() {
    const main = document.querySelector("main");
    if (main && main.scrollHeight > main.clientHeight) return main;
    return document.scrollingElement;
  }

  function scrollBy(pixels) {
    scroller().scrollBy({ top: pixels, behavior: "smooth" });
  }

  // One "page" = most of the visible height, so the last lines stay
  // on screen as context. One encoder click = a few lines of text.
  function pageHeight() {
    return Math.round(scroller().clientHeight * 0.8);
  }

  function lineHeight() {
    const text = document.querySelector("#book-content");
    const value = text ? parseFloat(getComputedStyle(text).lineHeight) : NaN;
    return Number.isFinite(value) ? value : 24;
  }

  const actions = {
    next: () => scrollBy(pageHeight()),
    prev: () => scrollBy(-pageHeight()),
    down: () => scrollBy(lineHeight() * 3),
    up: () => scrollBy(-lineHeight() * 3),
  };

  for (const [action, run] of Object.entries(actions)) {
    document.addEventListener("device:" + action, (event) => {
      run();
      event.preventDefault();   // handled: stop the key's own scrolling
    });
  }
})();