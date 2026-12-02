"use strict";

// The page's scrollbar: a thumb the size of iOS's scroll indicator on a field
// of Perlin noise that runs from the page's colour into white. As in Daniel
// Shiffman's noise sketches for p5.js, the field is noise in three dimensions;
// here the third is how far the page is scrolled, so scrolling down moves the
// field one way and scrolling up moves it back. The seed is new on every visit.
// Dragging on it scrolls the page. Its place and proportions follow
// superlogical's field (style.css, STYLE.md).
(() => {
  const CELL = 6; // px of the panel per noise sample; drawing it larger smooths between them
  const NOISE_SCALE = 0.008; // noise units per px across the panel
  // Two octaves, each half as strong as the last: soft shapes, a gradient more
  // than clouds (p5's default is four).
  const OCTAVES = 2;
  const FALLOFF = 0.5;
  const SCROLL_SCALE = 0.0006; // noise units per px the page scrolls
  // p5's noise is value noise on a square grid, and in a field this soft its
  // squares show; the mean of two copies of it, turned these many radians
  // different ways and set apart, hides them.
  const TURNS = [0.6, -0.9].map((turn) => [Math.cos(turn), Math.sin(turn)]);
  const APART = 40; // noise units between the two copies
  // The part of that mean's range that spans the colours: 0.21 to 0.54 from the
  // 1st to the 99th percentile, median 0.37 (100 seeds, 2026-12-02).
  const NOISE_SPAN = [0.21, 0.54];
  const LOW_TINT = 0.16; // how much of the accent the field's darker end takes
  const BORDER_ALPHA = 60;
  const THUMB_WIDTH = 6; // px, as iOS's scroll indicator and superlogical's on a phone
  const THUMB_MIN = 36; // px, the shortest the thumb gets on a long page
  const THUMB_INSET = 7; // px from the panel's right, top and bottom edges
  const THUMB_BORDER_ALPHA = 110;
  const CORNER = 14; // the panel's corner radius, as in style.css
  const SEED_RANGE = 2 ** 31;

  const { readTheme, tint } = tokens;
  const container = document.getElementById("scrollbar");
  const darkMode = matchMedia("(prefers-color-scheme: dark)");
  let theme;
  const cells = document.createElement("canvas"); // the noise, one pixel per cell, off the page
  let pending = false;

  function scrollRoom() {
    return document.documentElement.scrollHeight - innerHeight;
  }

  // The field's two ends: the panel's icy tint of the page's colour, and white,
  // the lighter of paper and ink (paper in light mode, ink in dark mode).
  function ends(p) {
    const paper = p.color(theme.paper);
    const ink = p.color(theme.ink);
    const white = p.lightness(paper) >= p.lightness(ink) ? paper : ink;
    return [p.lerpColor(paper, p.color(theme.accent), LOW_TINT).levels, white.levels];
  }

  function turnedNoise(p, [cos, sin], x, y, z) {
    return p.noise(x * cos - y * sin, x * sin + y * cos, z);
  }

  // How far a point of the panel is from the darker end towards white, 0 to 1.
  function fieldShare(p, x, y, z) {
    const [u, v] = [x * NOISE_SCALE, y * NOISE_SCALE];
    const mean = (turnedNoise(p, TURNS[0], u, v, z) + turnedNoise(p, TURNS[1], u + APART, v + APART, z)) / 2;
    return p.constrain(p.map(mean, ...NOISE_SPAN, 0, 1), 0, 1);
  }

  function drawField(p) {
    cells.width = Math.ceil(p.width / CELL) + 1;
    cells.height = Math.ceil(p.height / CELL) + 1;
    const context = cells.getContext("2d");
    const image = context.createImageData(cells.width, cells.height);
    const [low, high] = ends(p);
    const z = scrollY * SCROLL_SCALE;
    for (let index = 0; index < cells.width * cells.height; index += 1) {
      const share = fieldShare(p, (index % cells.width) * CELL, Math.floor(index / cells.width) * CELL, z);
      for (let channel = 0; channel < 3; channel += 1) {
        image.data[4 * index + channel] = low[channel] + (high[channel] - low[channel]) * share;
      }
      image.data[4 * index + 3] = 255;
    }
    context.putImageData(image, 0, 0);
    p.drawingContext.imageSmoothingQuality = "high";
    p.drawingContext.drawImage(cells, 0, 0, cells.width * CELL, cells.height * CELL);
  }

  // The thumb is as tall as the window's share of the page, as a scrollbar's is.
  function thumbOf(p) {
    const track = p.height - 2 * THUMB_INSET;
    const height = Math.min(track, Math.max(THUMB_MIN, (track * innerHeight) / document.documentElement.scrollHeight));
    const room = scrollRoom();
    const share = room > 0 ? p.constrain(scrollY / room, 0, 1) : 0;
    const inset = Math.min(THUMB_INSET, (p.width - THUMB_WIDTH) / 2);
    return { x: p.width - inset - THUMB_WIDTH, y: THUMB_INSET + share * (track - height), height, track };
  }

  function draw(p) {
    drawField(p);
    p.noFill();
    p.strokeWeight(1);
    p.stroke(tint(p, theme.accent, BORDER_ALPHA));
    p.rect(0.5, 0.5, p.width - 1, p.height - 1, Math.min(CORNER, p.width / 2));
    const thumb = thumbOf(p);
    p.fill(theme.paper);
    p.stroke(tint(p, theme.accent, THUMB_BORDER_ALPHA));
    p.rect(thumb.x, thumb.y, THUMB_WIDTH, thumb.height, THUMB_WIDTH / 2);
  }

  // A press or a drag puts the middle of the thumb under the pointer.
  function scrollToPointer(p, event) {
    const thumb = thumbOf(p);
    const y = event.clientY - p.canvas.getBoundingClientRect().top;
    const share = p.constrain((y - THUMB_INSET - thumb.height / 2) / Math.max(1, thumb.track - thumb.height), 0, 1);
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
      p.noiseDetail(OCTAVES, FALLOFF);
      p.noLoop();
      // This sketch is the page's scrollbar now; without it the browser's stays.
      document.documentElement.style.scrollbarWidth = "none";
      listen(p);
    };
    p.draw = () => draw(p);
    p.windowResized = () => p.resizeCanvas(container.clientWidth, container.clientHeight);
  }, container);
})();
