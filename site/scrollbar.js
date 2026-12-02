"use strict";

// The page's scrollbar, drawn as the fall of one snowflake: as the page scrolls
// down the flake falls and drifts sideways on Perlin noise, and it leaves a frame
// of itself at every step, so its whole way so far shows where on the page the
// reader is, the older frames fainter and greyer. The noise and the flake's turn
// are new on every visit. Dragging on it scrolls the page. Its place and
// proportions follow superlogical's field (style.css, STYLE.md).
(() => {
  const RADIUS_SHARE = 0.22; // the flake's radius, as a share of the panel's width
  const RADII = [4, 16]; // the least and the most it may be, in px
  const FALLING = 1.25; // the falling flake is this much bigger than its frames
  const FRAME_STEP = 2.4; // it leaves a frame every this many radii
  const SPIN = 0.012; // radians the flake turns per px it falls
  const NOISE_SCALE = 0.004; // how fast the drift changes, per px of fall
  // The part of noise's range that spans the panel: p5's noise is 0.15 to 0.78
  // from the 1st to the 99th percentile, median 0.44 (200 seeds, 2026-12-02), so
  // the flake seldom keeps to an edge.
  const NOISE_SPAN = [0.15, 0.78];
  const NEAR = 170; // a frame's alpha right behind the flake
  const FAR = 40; // and at the top of its way
  const CORNER = 14; // the panel's corner radius, as in style.css
  const SEED_RANGE = 2 ** 31;

  const { readTheme, tint, snowflake } = snow;
  const container = document.getElementById("scrollbar");
  const darkMode = matchMedia("(prefers-color-scheme: dark)");
  let theme;
  let firstTurn;
  let pending = false;

  function scrollRoom() {
    return document.documentElement.scrollHeight - innerHeight;
  }

  // Where the flake can be: its radius, and the track its centre keeps to.
  function track(p) {
    const radius = p.constrain(p.width * RADIUS_SHARE, ...RADII);
    const margin = radius * FALLING + 2;
    return { radius, top: margin, bottom: p.height - margin, span: Math.max(0, p.width - 2 * margin) };
  }

  function flakeAt(p, path, y) {
    const share = p.constrain(p.map(p.noise(y * NOISE_SCALE), ...NOISE_SPAN, 0, 1), 0, 1);
    return { x: p.width / 2 + (share - 0.5) * path.span, turn: firstTurn + y * SPIN };
  }

  function drawPanel(p) {
    p.stroke(tint(p, theme.accent, 60));
    p.strokeWeight(1);
    p.fill(tint(p, theme.accent, 14));
    p.rect(0.5, 0.5, p.width - 1, p.height - 1, Math.min(CORNER, p.width / 2));
    p.noFill();
  }

  function draw(p) {
    p.clear();
    drawPanel(p);
    const path = track(p);
    const room = scrollRoom();
    const here = path.top + (room > 0 ? p.constrain(scrollY / room, 0, 1) : 0) * (path.bottom - path.top);
    const near = tint(p, theme.accent, NEAR);
    const far = tint(p, theme.muted, FAR);
    p.strokeWeight(path.radius > RADII[0] ? 1.2 : 1);
    for (let y = path.top; y < here; y += path.radius * FRAME_STEP) {
      const { x, turn } = flakeAt(p, path, y);
      p.stroke(p.lerpColor(near, far, (here - y) / Math.max(1, path.bottom - path.top)));
      snowflake(p, x, y, path.radius, turn);
    }
    const { x, turn } = flakeAt(p, path, here);
    p.stroke(theme.accent);
    p.strokeWeight(1.6);
    snowflake(p, x, here, path.radius * FALLING, turn);
  }

  // The flake's track stands for the page: a press or a drag at a height on it
  // scrolls the page to the same share of its length.
  function scrollToPointer(p, event) {
    const path = track(p);
    const y = event.clientY - p.canvas.getBoundingClientRect().top;
    const share = p.constrain((y - path.top) / Math.max(1, path.bottom - path.top), 0, 1);
    scrollTo({ top: share * scrollRoom(), behavior: "instant" });
  }

  // Several scroll events can come in one frame; the panel is drawn once a frame.
  function redrawSoon(p) {
    if (!pending) {
      pending = true;
      requestAnimationFrame(() => {
        pending = false;
        p.redraw();
      });
    }
  }

  function listen(p) {
    const canvas = p.canvas;
    canvas.setAttribute("aria-hidden", "true");
    canvas.addEventListener("pointerdown", (event) => {
      canvas.setPointerCapture(event.pointerId);
      scrollToPointer(p, event);
    });
    canvas.addEventListener("pointermove", (event) => {
      if (canvas.hasPointerCapture(event.pointerId)) {
        scrollToPointer(p, event);
      }
    });
    addEventListener("scroll", () => redrawSoon(p), { passive: true });
    // The page grows or shrinks, as when the window changes width.
    new ResizeObserver(() => redrawSoon(p)).observe(document.body);
    darkMode.addEventListener("change", () => {
      theme = readTheme();
      redrawSoon(p);
    });
  }

  new p5((p) => {
    p.setup = () => {
      theme = readTheme();
      p.createCanvas(container.clientWidth, container.clientHeight);
      p.noiseSeed(Math.floor(Math.random() * SEED_RANGE));
      firstTurn = Math.random() * Math.PI;
      p.noLoop();
      // This sketch is the page's scrollbar now; without it the browser's stays.
      document.documentElement.style.scrollbarWidth = "none";
      listen(p);
    };
    p.draw = () => draw(p);
    p.windowResized = () => p.resizeCanvas(container.clientWidth, container.clientHeight);
  }, container);
})();
