"use strict";

// What the sketches share: the tokens of style.css, read for a canvas, and the
// snowflake they draw. They run on p5.js (vendor/p5.min.js) in instance mode.
const snow = (() => {
  const ARMS = 6;
  const SIXTH = Math.PI / 3;
  // Side arms leave an arm at these shares of its length, one to each side at
  // 60 degrees, and are arms themselves, half as long as the rest of the arm.
  const SIDE_ARMS = [0.4, 0.7].flatMap((at) => [[at, -1], [at, 1]]);
  const SIDE_LENGTH = 0.5;
  const LONGEST_SIDE = (1 - 0.4) * SIDE_LENGTH; // the first side arm's share of its arm
  // A flake grows another level of side arms while the longest of them stays at
  // least this long, in px, so a bigger flake is a deeper pattern.
  const SHORTEST_ARM = 1.5;
  const MAX_DEPTH = 3;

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

  // Example: a radius of 4px gives 0 levels, a plain six-armed star; 8px gives 1
  // and 20px gives 2.
  function depthOf(radius) {
    const levels = Math.floor(Math.log(radius / SHORTEST_ARM) / Math.log(1 / LONGEST_SIDE));
    return Math.max(0, Math.min(MAX_DEPTH, levels));
  }

  function arm(p, length, depth) {
    p.line(0, 0, length, 0);
    if (depth === 0) {
      return;
    }
    for (const [at, side] of SIDE_ARMS) {
      p.push();
      p.translate(length * at, 0);
      p.rotate(side * SIXTH);
      arm(p, length * (1 - at) * SIDE_LENGTH, depth - 1);
      p.pop();
    }
  }

  // Six arms, each grown by recursion: an arm carries smaller arms, which carry
  // smaller ones, as many levels deep as the flake's radius allows. It draws
  // with the current stroke.
  function snowflake(p, x, y, radius, turn) {
    const depth = depthOf(radius);
    p.push();
    p.translate(x, y);
    p.rotate(turn);
    for (let index = 0; index < ARMS; index += 1) {
      arm(p, radius, depth);
      p.rotate(SIXTH);
    }
    p.pop();
  }

  return { readTheme, tint, snowflake };
})();
