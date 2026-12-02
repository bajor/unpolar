"use strict";

// The page's progress: a bar along the top of the window that fills as the
// page scrolls down and empties as it scrolls back up; its outline is always
// there. The fill is a gradient of Perlin noise between the page's colour and
// its blue, the accent of the yes and no buttons, after Daniel Shiffman's noise
// sketches for p5.js: noise in three dimensions, along the bar, across it and,
// as the third, how far the page is scrolled, so the gradient shifts as the page
// scrolls and comes back as it scrolls back. The seed is new on every visit. A
// press or a drag on the bar scrolls the page.
(() => {
  const CELL = 3; // px of the bar per noise sample; drawing it larger smooths between them
  const NOISE_SCALE = 0.012; // noise units per px of the bar
  const SCROLL_SCALE = 0.0015; // noise units per px the page scrolls
  const OCTAVES = 2; // each half as strong as the last: soft shapes
  const FALLOFF = 0.5;
  // The part of noise's range that spans the gradient: with two octaves p5's 3D
  // noise is 0.14 to 0.61 from the 1st to the 99th percentile, median 0.38
  // (100 seeds, 2026-12-02).
  const NOISE_SPAN = [0.14, 0.61];
  const OUTLINE_ALPHA = 150;
  const SEED_RANGE = 2 ** 31;

  const { readTheme, tint } = tokens;
  const container = document.getElementById("progress");
  const darkMode = matchMedia("(prefers-color-scheme: dark)");
  const cells = document.createElement("canvas"); // the noise, one pixel per cell, off the page
  let theme;
  let pending = false;

  function scrollRoom() {
    return document.documentElement.scrollHeight - innerHeight;
  }

  function progress() {
    const room = scrollRoom();
    return room > 0 ? Math.min(1, Math.max(0, scrollY / room)) : 0;
  }

  // The colour at a place of the bar, from the page's colour to the blue.
  function colourAt(p, [paper, blue], x, y, z) {
    const share = p.constrain(p.map(p.noise(x * NOISE_SCALE, y * NOISE_SCALE, z), ...NOISE_SPAN, 0, 1), 0, 1);
    return [0, 1, 2].map((channel) => paper[channel] + (blue[channel] - paper[channel]) * share);
  }

  // The filled part, as wide as the page's scrolled share, with round ends.
  function drawFill(p) {
    const width = progress() * p.width;
    if (width < 1) {
      return;
    }
    cells.width = Math.ceil(width / CELL) + 1;
    cells.height = Math.ceil(p.height / CELL) + 1;
    const context = cells.getContext("2d");
    const image = context.createImageData(cells.width, cells.height);
    const colours = [theme.paper, theme.accent].map((hex) => p.color(hex).levels);
    const z = scrollY * SCROLL_SCALE;
    for (let index = 0; index < cells.width * cells.height; index += 1) {
      const rgb = colourAt(p, colours, (index % cells.width) * CELL, Math.floor(index / cells.width) * CELL, z);
      image.data.set([...rgb, 255], 4 * index);
    }
    context.putImageData(image, 0, 0);
    const canvas = p.drawingContext;
    canvas.save();
    canvas.beginPath();
    canvas.roundRect(0, 0, width, p.height, p.height / 2);
    canvas.clip();
    canvas.imageSmoothingQuality = "high";
    canvas.drawImage(cells, 0, 0, cells.width * CELL, cells.height * CELL);
    canvas.restore();
  }

  // The empty part is the page's colour, so the page does not show through it
  // as it scrolls under the bar.
  function draw(p) {
    p.clear();
    p.noStroke();
    p.fill(theme.paper);
    p.rect(0, 0, p.width, p.height, p.height / 2);
    drawFill(p);
    p.noFill();
    p.strokeWeight(1);
    p.stroke(tint(p, theme.accent, OUTLINE_ALPHA));
    p.rect(0.5, 0.5, p.width - 1, p.height - 1, (p.height - 1) / 2);
  }

  // The bar stands for the page: a press or a drag at a place along it scrolls
  // the page to the same share of its length.
  function scrollToPointer(p, event) {
    const x = event.clientX - p.canvas.getBoundingClientRect().left;
    scrollTo({ top: p.constrain(x / p.width, 0, 1) * scrollRoom(), behavior: "instant" });
  }

  // Several scroll events can come in one frame; the bar is drawn once a frame.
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
      p.noiseDetail(OCTAVES, FALLOFF);
      p.noLoop();
      // The bar shows where the reader is, so the browser's scrollbar goes.
      document.documentElement.style.scrollbarWidth = "none";
      listen(p);
    };
    p.draw = () => draw(p);
    p.windowResized = () => p.resizeCanvas(container.clientWidth, container.clientHeight);
  }, container);
})();
