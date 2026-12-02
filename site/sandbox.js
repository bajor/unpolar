"use strict";

// An impression of unpolar, not the app. You add a filter, a question in your
// words, pick the answers that dim a post, and the made-up posts the pretend
// model answers that way frost over; tap one to show it again. The colours, the
// font and the sizes are the tokens of style.css, so the sketch keeps the house
// style (STYLE.md).
(() => {
  const THRESHOLD = 0.8; // a post dims when its answer is at least this likely
  const TYPING_MS = 38; // per typed character of the question
  const EASE = 0.14; // share of the remaining way an animation moves each frame
  const FRAME_RATE = 30;
  const FLAKE_COUNT = 42;
  const CRYSTAL_COUNT = 7;
  const PAD = 12;
  const INSET = 12;
  const FADE = 48; // the feed's lower edge fades out over this height
  const FADE_STEPS = 12;
  const GAP = 8;
  const RADIUS = 12;
  const LINE = 1.4; // line height, as a multiple of the text size
  const PILL = 2.2; // button height, as a multiple of the note size
  const FADED_TEXT = 0.75; // share of a dimmed post's text that fades
  const RIPPLE_MS = 1600;
  const ANSWERS = ["yes", "no", "don't know"];
  const KEYS = { y: "yes", n: "no", d: "don't know" };
  const QUESTIONS = [
    "Is this post trying to make me angry?",
    "Does this post call people names?",
    "Is this post about food?",
  ];
  // Each post's made-up answer to each question above, and how likely it is.
  // A calm post comes second, so even a narrow canvas shows one that stays.
  const POSTS = [
    { author: "@north_wind", text: "Only idiots put pineapple on pizza. If you do, unfollow me. Now.",
      answers: [["yes", 0.93], ["yes", 0.9], ["yes", 0.97]] },
    { author: "@fjord_morning", text: "Sunrise over the ice today. Quiet, cold and very blue.",
      answers: [["no", 0.97], ["no", 0.99], ["no", 0.95]] },
    { author: "@loud_takes", text: "You are either with us or you are the problem. NO middle ground!!!",
      answers: [["yes", 0.98], ["don't know", 0.84], ["no", 0.99]] },
    { author: "@tab_supremacy", text: "Spaces people are ruining software for everyone. There is no debate.",
      answers: [["yes", 0.86], ["don't know", 0.61], ["no", 0.99]] },
  ];
  const LABEL = "A sketch of unpolar with made-up posts. Press Enter to add a filter or to change "
    + "its question; Y, N or D to dim the posts the model answers yes, no or don't know; Escape "
    + "to remove the filter. Click a dimmed post to show it.";

  const container = document.getElementById("sandbox");
  const sheet = document.querySelector(".sheet");
  const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)");
  const darkMode = matchMedia("(prefers-color-scheme: dark)");
  const state = {
    open: false,
    question: 0,
    typingStart: 0,
    selected: new Set(),
    posts: POSTS.map((post) => ({ ...post, dim: 0, revealed: false, crystals: crystals() })),
    flakes: [],
    hits: [],
    bar: 0,
  };
  let theme;

  function crystals() {
    return Array.from({ length: CRYSTAL_COUNT }, () => ({
      x: Math.random(), y: Math.random(), size: 4 + Math.random() * 7, turn: Math.random() * Math.PI,
    }));
  }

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

  // p5 1.x quotes a font value that holds a space, which turns a list into one
  // unknown name; so the canvas gets the token's list without the names that
  // hold one. -apple-system comes first, so Apple devices see the same font.
  function canvasFont(list) {
    return list.split(",").map((name) => name.trim()).filter((name) => !/\s/.test(name)).join(",");
  }

  function tint(p, hex, alpha) {
    const color = p.color(hex);
    color.setAlpha(alpha);
    return color;
  }

  function ease() {
    return reduceMotion.matches ? 1 : EASE;
  }

  function pillHeight() {
    return theme.note * PILL;
  }

  // Actions.

  function typed(p) {
    return reduceMotion.matches ? Infinity : Math.floor((p.millis() - state.typingStart) / TYPING_MS);
  }

  function questionShown(p) {
    return typed(p) >= QUESTIONS[state.question].length;
  }

  function ask(p, question) {
    state.open = true;
    state.question = question;
    state.typingStart = p.millis();
    state.selected.clear();
    state.posts.forEach((post) => { post.revealed = false; });
  }

  function nextQuestion(p) {
    ask(p, state.open ? (state.question + 1) % QUESTIONS.length : 0);
  }

  function removeFilter() {
    state.open = false;
    state.selected.clear();
    state.posts.forEach((post) => { post.revealed = false; });
  }

  function toggle(p, answer) {
    if (!state.open || !questionShown(p)) {
      return;
    }
    if (state.selected.has(answer)) {
      state.selected.delete(answer);
    } else {
      state.selected.add(answer);
    }
  }

  function matches(post) {
    const [answer, chance] = post.answers[state.question];
    return state.open && state.selected.has(answer) && chance >= THRESHOLD;
  }

  // Drawing.

  function wrap(p, text, width) {
    const lines = [];
    let line = "";
    for (const word of text.split(" ")) {
      const longer = line ? `${line} ${word}` : word;
      if (line && p.textWidth(longer) > width) {
        lines.push(line);
        line = word;
      } else {
        line = longer;
      }
    }
    return [...lines, line];
  }

  function pillWidth(p, label) {
    p.textSize(theme.note);
    p.textStyle(p.BOLD);
    return p.textWidth(label) + pillHeight();
  }

  function pill(p, label, x, y, filled, action) {
    const width = pillWidth(p, label);
    const height = pillHeight();
    p.strokeWeight(1.5);
    p.stroke(theme.accent);
    p.fill(filled ? theme.accent : tint(p, theme.paper, 0));
    p.rect(x, y, width, height, height / 2);
    p.noStroke();
    p.fill(filled ? theme.paper : theme.accent);
    p.textAlign(p.CENTER, p.CENTER);
    p.text(label, x + width / 2, y + height / 2);
    p.textAlign(p.LEFT, p.TOP);
    p.textStyle(p.NORMAL);
    state.hits.push({ x, y, width, height, action });
    return width;
  }

  function drawFlakes(p) {
    const motion = reduceMotion.matches ? 0 : 1;
    p.noStroke();
    p.fill(tint(p, theme.muted, 60));
    for (const flake of state.flakes) {
      flake.y = (flake.y + flake.fall * motion) % p.height;
      const sway = Math.sin(flake.sway + p.millis() / 1500) * 6 * motion;
      p.circle(flake.x + sway, flake.y, flake.size * 2);
    }
  }

  function makeFlakes(p) {
    state.flakes = Array.from({ length: FLAKE_COUNT }, () => ({
      x: Math.random() * p.width, y: Math.random() * p.height, size: 1 + Math.random() * 2.5,
      fall: 0.2 + Math.random() * 0.5, sway: Math.random() * Math.PI * 2,
    }));
  }

  function drawAddButton(p) {
    const height = pillHeight();
    const phase = reduceMotion.matches ? 1 : (p.millis() % RIPPLE_MS) / RIPPLE_MS;
    const grow = phase * 7;
    const width = pillWidth(p, "+ Add filter");
    p.noFill();
    p.strokeWeight(1.5);
    p.stroke(tint(p, theme.accent, 160 * (1 - phase)));
    p.rect(PAD - grow, PAD - grow, width + 2 * grow, height + 2 * grow, height / 2 + grow);
    pill(p, "+ Add filter", PAD, PAD, true, () => nextQuestion(p));
    const hint = "Ask every post a question of your own.";
    p.textSize(theme.note);
    p.textStyle(p.NORMAL);
    if (PAD + width + 2 * GAP + p.textWidth(hint) < p.width - PAD) {
      p.noStroke();
      p.fill(theme.muted);
      p.textAlign(p.LEFT, p.CENTER);
      p.text(hint, PAD + width + 2 * GAP, PAD + height / 2);
      p.textAlign(p.LEFT, p.TOP);
    }
  }

  function questionLines(p) {
    p.textSize(theme.text);
    p.textStyle(p.BOLD);
    const buttons = 2 * pillHeight() + 2 * GAP;
    const lines = wrap(p, QUESTIONS[state.question], p.width - 2 * PAD - buttons);
    p.textStyle(p.NORMAL);
    return lines;
  }

  function barHeight(p) {
    return state.open ? questionLines(p).length * theme.text * LINE + PAD / 2 + pillHeight() : pillHeight();
  }

  function drawQuestion(p) {
    const lines = questionLines(p);
    const lineHeight = theme.text * LINE;
    let left = typed(p);
    let caret = null;
    p.textSize(theme.text);
    p.textStyle(p.BOLD);
    p.noStroke();
    p.fill(theme.ink);
    lines.forEach((line, index) => {
      const shown = line.slice(0, Math.max(0, left));
      p.text(shown, PAD, PAD + index * lineHeight);
      if (left >= 0 && left <= line.length) {
        caret = { x: PAD + p.textWidth(shown), y: PAD + index * lineHeight };
      }
      left -= line.length + 1;
    });
    p.textStyle(p.NORMAL);
    if (caret && !questionShown(p)) {
      p.fill(theme.accent);
      p.rect(caret.x + 2, caret.y + 2, 2, theme.text);
    }
    const remove = p.width - PAD - pillWidth(p, "×");
    pill(p, "×", remove, PAD, false, removeFilter);
    pill(p, "↻", remove - GAP - pillWidth(p, "↻"), PAD, false, () => nextQuestion(p));
    if (questionShown(p)) {
      drawChoices(p, PAD + lines.length * lineHeight + PAD / 2);
    }
  }

  function drawChoices(p, y) {
    p.textSize(theme.note);
    p.noStroke();
    p.fill(theme.muted);
    p.textAlign(p.LEFT, p.CENTER);
    p.text("Dim if:", PAD, y + pillHeight() / 2);
    p.textAlign(p.LEFT, p.TOP);
    let x = PAD + p.textWidth("Dim if:") + GAP;
    for (const answer of ANSWERS) {
      x += pill(p, answer, x, y, state.selected.has(answer), () => toggle(p, answer)) + GAP;
    }
  }

  function star(p, x, y, radius, turn) {
    p.push();
    p.translate(x, y);
    p.rotate(turn);
    for (let arm = 0; arm < 6; arm += 1) {
      p.line(0, 0, radius, 0);
      p.line(radius * 0.6, 0, radius * 0.85, radius * 0.22);
      p.line(radius * 0.6, 0, radius * 0.85, -radius * 0.22);
      p.rotate(Math.PI / 3);
    }
    p.pop();
  }

  function frost(p, post, box) {
    if (post.dim < 0.01) {
      return;
    }
    p.noStroke();
    p.fill(tint(p, theme.paper, 170 * post.dim));
    p.rect(box.x, box.y, box.width, box.height, RADIUS);
    p.stroke(tint(p, theme.accent, 150 * post.dim));
    p.strokeWeight(1.2);
    for (const crystal of post.crystals) {
      star(p, box.x + crystal.x * box.width, box.y + crystal.y * box.height, crystal.size * post.dim, crystal.turn);
    }
  }

  function verdict(p, post, box) {
    if (!state.open || !questionShown(p)) {
      return;
    }
    const [answer, chance] = post.answers[state.question];
    const short = `${answer} ${chance.toFixed(2)}`;
    let label = short;
    if (matches(post)) {
      label = post.revealed ? `${short} · shown` : `${short} · dimmed, tap to show`;
    }
    p.textSize(theme.note);
    if (p.textWidth(label) > box.width / 2) {
      label = matches(post) && !post.revealed ? `${short} · dimmed` : short;
    }
    p.noStroke();
    p.fill(theme.muted);
    p.textAlign(p.RIGHT, p.TOP);
    p.text(label, box.x + box.width - INSET, box.y + INSET);
    p.textAlign(p.LEFT, p.TOP);
  }

  function drawPost(p, post, y) {
    p.textSize(theme.note);
    const box = { x: PAD, y, width: p.width - 2 * PAD };
    const lines = wrap(p, post.text, box.width - 2 * INSET);
    const lineHeight = theme.note * LINE;
    box.height = 2 * INSET + lineHeight * (lines.length + 1);
    post.dim += ((matches(post) && !post.revealed ? 1 : 0) - post.dim) * ease();
    p.stroke(tint(p, theme.accent, 70));
    p.strokeWeight(1);
    p.fill(tint(p, theme.accent, 14));
    p.rect(box.x, box.y, box.width, box.height, RADIUS);
    const alpha = 255 * (1 - FADED_TEXT * post.dim);
    p.noStroke();
    p.textStyle(p.BOLD);
    p.fill(tint(p, theme.muted, alpha));
    p.text(post.author, box.x + INSET, y + INSET);
    p.textStyle(p.NORMAL);
    p.fill(tint(p, theme.ink, alpha));
    lines.forEach((line, index) => p.text(line, box.x + INSET, y + INSET + lineHeight * (index + 1)));
    frost(p, post, box);
    verdict(p, post, box);
    if (matches(post)) {
      state.hits.push({ ...box, action: () => { post.revealed = !post.revealed; } });
    }
    return box.height;
  }

  function draw(p) {
    p.clear();
    state.hits = [];
    drawFlakes(p);
    state.bar += (barHeight(p) - state.bar) * ease();
    if (state.open) {
      drawQuestion(p);
    } else {
      drawAddButton(p);
    }
    let y = PAD + state.bar + PAD;
    for (const post of state.posts) {
      y += drawPost(p, post, y) + GAP;
    }
    fadeLowerEdge(p);
  }

  // The feed goes on below the canvas, as a feed does.
  function fadeLowerEdge(p) {
    const step = FADE / FADE_STEPS;
    p.noStroke();
    for (let index = 1; index <= FADE_STEPS; index += 1) {
      p.fill(tint(p, theme.paper, (255 * index) / FADE_STEPS));
      p.rect(0, p.height - FADE + (index - 1) * step, p.width, step + 1);
    }
  }

  // Input and lifecycle.

  function hitAt(event, canvas) {
    const box = canvas.getBoundingClientRect();
    const x = event.clientX - box.left;
    const y = event.clientY - box.top;
    return state.hits.find((hit) => x >= hit.x && x <= hit.x + hit.width && y >= hit.y && y <= hit.y + hit.height);
  }

  function onKey(p, event) {
    if (event.ctrlKey || event.metaKey || event.altKey) {
      return;
    }
    const answer = KEYS[event.key.toLowerCase()];
    if (event.key === "Enter" || event.key === " ") {
      nextQuestion(p);
    } else if (event.key === "Escape") {
      removeFilter();
    } else if (answer) {
      toggle(p, answer);
    } else {
      return;
    }
    event.preventDefault();
  }

  // Drawing stops while the sheet covers the sketch or it is scrolled away.
  function pauseWhenCovered(p) {
    const box = container.getBoundingClientRect();
    const covered = box.bottom <= 0 || sheet.getBoundingClientRect().top <= box.top;
    if (covered && p.isLooping()) {
      p.noLoop();
    } else if (!covered && !p.isLooping()) {
      p.loop();
    }
  }

  function listen(p) {
    const canvas = p.canvas;
    canvas.tabIndex = 0;
    canvas.setAttribute("role", "img");
    canvas.setAttribute("aria-label", LABEL);
    canvas.addEventListener("click", (event) => hitAt(event, canvas)?.action());
    canvas.addEventListener("mousemove", (event) => {
      canvas.style.cursor = hitAt(event, canvas) ? "pointer" : "default";
    });
    canvas.addEventListener("keydown", (event) => onKey(p, event));
    darkMode.addEventListener("change", () => { theme = readTheme(); });
    addEventListener("scroll", () => pauseWhenCovered(p), { passive: true });
  }

  new p5((p) => {
    p.setup = () => {
      container.replaceChildren();
      theme = readTheme();
      p.createCanvas(container.clientWidth, container.clientHeight);
      p.frameRate(FRAME_RATE);
      p.textFont(canvasFont(theme.font));
      p.textAlign(p.LEFT, p.TOP);
      state.bar = pillHeight();
      makeFlakes(p);
      listen(p);
    };
    p.draw = () => draw(p);
    // Showing or hiding a phone's address bar resizes the window, not the sketch.
    p.windowResized = () => {
      pauseWhenCovered(p);
      if (container.clientWidth === p.width && container.clientHeight === p.height) {
        return;
      }
      p.resizeCanvas(container.clientWidth, container.clientHeight);
      makeFlakes(p);
    };
  }, container);
})();
