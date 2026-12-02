"use strict";

// What the sketches share: the tokens of style.css, read for a canvas. They run
// on p5.js (vendor/p5.min.js) in instance mode.
const tokens = (() => {
  function readTheme() {
    const style = getComputedStyle(document.documentElement);
    const token = (name) => style.getPropertyValue(name).trim();
    const rem = parseFloat(style.fontSize);
    return {
      ink: token("--color-ink"), paper: token("--color-paper"),
      muted: token("--color-muted"), accent: token("--color-accent"), font: token("--font"),
      text: parseFloat(token("--size-text")) * rem, note: parseFloat(token("--size-note")) * rem,
    };
  }

  function tint(p, hex, alpha) {
    const color = p.color(hex);
    color.setAlpha(alpha);
    return color;
  }

  return { readTheme, tint };
})();
