"use strict";

// An impression of unpolar, not the app. You add a filter, a question in your
// words, pick the answers that dim a post, and the made-up posts the pretend
// model answers that way frost over; tap one to show it again. The feed moves on
// by itself a post at a time, as a thumb scrolls a phone, each post stopping in
// the middle of the sketch, and starts again from the first post after the
// last; drag it to scroll it yourself. The colours, the
// font and the sizes are the tokens of style.css, so the sketch keeps the house
// style (STYLE.md).
(() => {
  const THRESHOLD = 0.8; // a post dims when its answer is at least this likely
  const TYPING_MS = 38; // per typed character of the question
  const EASE = 0.14; // share of the remaining way an animation moves each frame
  const FRAME_RATE = 30;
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
  const STEP_MS = 3200; // the feed moves on one post by itself this often
  const SNAP_MS = 200; // once the wheel has stopped this long, the nearest post moves to the middle
  const HOLD_MS = 5000; // after the reader's own input it waits this long
  const DRAG_SLOP = 6; // a press that moves less than this, in px, is a tap
  const TRANSPARENT = "rgba(0, 0, 0, 0)"; // the colour browsers give background: none
  // The sketch takes input only while the header is at least this opaque; a
  // fainter sketch still draws, but a finger on it scrolls the page.
  const ACTIVE_OPACITY = 0.5;
  const ANSWERS = ["yes", "no"];
  const KEYS = { y: "yes", n: "no" };
  const QUESTIONS = [
    "Is this post trying to make me angry?",
    "Does this post call people names?",
    "Is this post about food?",
  ];
  // Each post's made-up answer to each question above, and how likely it is.
  // A calm post comes second, so even a narrow canvas shows one that stays.
  // About a minute of steps goes by before the first post comes round again.
  const POSTS = [
    { author: "@north_wind", text: "Only idiots put pineapple on pizza. If you do, unfollow me. Now.",
      answers: [["yes", 0.93], ["yes", 0.9], ["yes", 0.97]] },
    { author: "@fjord_morning", text: "Sunrise over the ice today. Quiet, cold and very blue.",
      answers: [["no", 0.97], ["no", 0.99], ["no", 0.95]] },
    { author: "@loud_takes", text: "You are either with us or you are the problem. NO middle ground!!!",
      answers: [["yes", 0.98], ["no", 0.84], ["no", 0.99]] },
    { author: "@tab_supremacy", text: "Spaces people are ruining software for everyone. There is no debate.",
      answers: [["yes", 0.86], ["no", 0.61], ["no", 0.99]] },
    { author: "@snow_owl", text: "Made cinnamon buns with cardamom. The whole kitchen smells like a bakery.",
      answers: [["no", 0.96], ["no", 0.99], ["yes", 0.98]] },
    { author: "@cold_facts", text: "Anyone who wears socks with sandals has given up on life. Pathetic.",
      answers: [["yes", 0.91], ["yes", 0.88], ["no", 0.97]] },
    { author: "@aurora_notes", text: "Green lights over the harbour tonight, for about ten minutes.",
      answers: [["no", 0.98], ["no", 0.99], ["no", 0.97]] },
    { author: "@hot_take_harald", text: "Cats are better than dogs, and dog people know it. Cope.",
      answers: [["yes", 0.82], ["no", 0.66], ["no", 0.96]] },
    { author: "@krill_kitchen", text: "Ketchup on scrambled eggs is a crime, and you are all criminals.",
      answers: [["yes", 0.84], ["yes", 0.81], ["yes", 0.95]] },
    { author: "@ice_shelf", text: "The library has a new reading corner by the window. Bring a blanket.",
      answers: [["no", 0.97], ["no", 0.99], ["no", 0.9]] },
    { author: "@winter_only", text: "Summer people are clowns. Sweating is not a personality.",
      answers: [["yes", 0.89], ["yes", 0.92], ["no", 0.98]] },
    { author: "@berry_picker", text: "Cloudberries are finally ripe. Jam this weekend if the weather holds.",
      answers: [["no", 0.97], ["no", 0.99], ["yes", 0.97]] },
    { author: "@comma_police", text: "Skip the Oxford comma and I cannot take a word you say seriously.",
      answers: [["yes", 0.74], ["no", 0.79], ["no", 0.98]] },
    { author: "@polar_dad", text: "Fixed the sled with a bit of rope. The kids say it is faster now.",
      answers: [["no", 0.98], ["no", 0.99], ["no", 0.96]] },
    { author: "@rage_bait_daily", text: "Cereal before milk. Everyone who disagrees is a fool, sorry not sorry.",
      answers: [["yes", 0.95], ["yes", 0.93], ["yes", 0.9]] },
    { author: "@tundra_runner", text: "Ran 10k at minus 15. Eyelashes froze, mood excellent.",
      answers: [["no", 0.96], ["no", 0.99], ["no", 0.93]] },
    { author: "@dark_mode_or_die", text: "Light mode users, what is wrong with you? Seriously, what?",
      answers: [["yes", 0.87], ["no", 0.58], ["no", 0.99]] },
    { author: "@harbour_seal", text: "Fish soup at the market stall again. Same table, same view.",
      answers: [["no", 0.97], ["no", 0.99], ["yes", 0.96]] },
  ];
  const LABEL = "A sketch of unpolar with made-up posts that move on by themselves. Press Enter to "
    + "add a filter or to change its question; Y or N to dim the posts the model answers yes or no; "
    + "the up and down arrows to move through the posts; Escape to remove the filter. Click a dimmed "
    + "post to show it.";

  const container = document.getElementById("sandbox");
  const header = document.querySelector("header");
  const sheet = document.querySelector(".sheet");
  const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)");
  const darkMode = matchMedia("(prefers-color-scheme: dark)");
  const state = {
    open: false,
    question: 0,
    typingStart: 0,
    selected: new Set(),
    posts: POSTS.map((post) => ({ ...post, dim: 0, revealed: false })),
    hits: [],
    bar: 0,
    scroll: 0, // how far the feed has moved, in px; it repeats, so it has no end
    target: 0, // where the feed is moving to
    nextStep: STEP_MS,
    snapAt: null, // when the nearest post moves to the middle after the wheel
    lap: 0, // the feed's length, in px, from one post to the same post a round later
    active: true, // whether the sketch takes input (pauseWhenHidden)
    drag: null,
    dragged: false,
    layout: [],
    layoutKey: "",
  };
  const { readTheme, tint } = tokens;
  let theme;

  // p5 1.x quotes a font value that holds a space, which turns a list into one
  // unknown name; so the canvas gets the token's list without the names that
  // hold one. -apple-system comes first, so Apple devices see the same font.
  function canvasFont(list) {
    return list.split(",").map((name) => name.trim()).filter((name) => !/\s/.test(name)).join(",");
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

  // The reader's own input stops the steps for a while.
  function hold(p) {
    state.nextStep = p.millis() + HOLD_MS;
  }

  function scrollFeed(p, by) {
    state.target += by;
    state.snapAt = p.millis() + SNAP_MS;
    hold(p);
  }

  // The scroll that puts a post's middle in the middle of the canvas, whether
  // the filter bar is open or closed. `lap` counts the rounds of the feed, so the
  // scroll keeps growing as the feed goes round.
  function centred(p, index, lap) {
    const entry = feedLayout(p)[index];
    return lap * state.lap + entry.top + entry.height / 2 - p.height / 2;
  }

  // The post whose middle is nearest the middle of the canvas at a scroll.
  function nearest(p, scroll) {
    const posts = feedLayout(p).map((entry, index) => index);
    const lap = Math.floor((scroll + p.height / 2) / state.lap);
    const candidates = [lap - 1, lap, lap + 1].flatMap((round) => posts.map((index) => ({ index, lap: round })));
    const distance = ({ index, lap: round }) => Math.abs(centred(p, index, round) - scroll);
    return candidates.reduce((best, candidate) => (distance(candidate) < distance(best) ? candidate : best));
  }

  function snap(p, scroll) {
    const { index, lap } = nearest(p, scroll);
    return centred(p, index, lap);
  }

  // The scroll one post on (by 1) or back (by -1) from the post nearest the
  // middle; after the last post comes the first of the next round.
  function stepFrom(p, scroll, by) {
    const count = feedLayout(p).length;
    const { index, lap } = nearest(p, scroll);
    const next = index + by;
    return centred(p, ((next % count) + count) % count, lap + Math.floor(next / count));
  }

  // The feed moves on a post by itself, unless motion is reduced, and eases to it.
  function moveFeed(p) {
    const now = p.millis();
    if (!reduceMotion.matches && now >= state.nextStep) {
      state.target = stepFrom(p, state.target, 1);
      state.nextStep = now + STEP_MS;
    }
    if (state.snapAt !== null && now >= state.snapAt) {
      state.target = snap(p, state.target);
      state.snapAt = null;
    }
    state.scroll += (state.target - state.scroll) * ease();
    for (const post of state.posts) {
      post.dim += ((matches(post) && !post.revealed ? 1 : 0) - post.dim) * ease();
    }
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

  // The question wraps clear of the ↻ and × buttons drawQuestion puts beside it.
  function questionLines(p) {
    const buttons = pillWidth(p, "↻") + pillWidth(p, "×") + 2 * GAP;
    p.textSize(theme.text);
    p.textStyle(p.BOLD);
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

  function frost(p, post, box) {
    if (post.dim < 0.01) {
      return;
    }
    p.noStroke();
    p.fill(tint(p, theme.paper, 170 * post.dim));
    p.rect(box.x, box.y, box.width, box.height, RADIUS);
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

  // Each post's lines, height and top in the feed at the canvas's width,
  // measured again when the width or the text size changes.
  function feedLayout(p) {
    const key = `${p.width} ${theme.note}`;
    if (state.layoutKey !== key) {
      p.textSize(theme.note);
      p.textStyle(p.NORMAL);
      const width = p.width - 2 * PAD - 2 * INSET;
      let top = 0;
      state.layout = state.posts.map((post) => {
        const lines = wrap(p, post.text, width);
        const entry = { post, lines, top, height: 2 * INSET + theme.note * LINE * (lines.length + 1) };
        top += entry.height + GAP;
        return entry;
      });
      state.lap = top;
      state.layoutKey = key;
    }
    return state.layout;
  }

  function drawPost(p, { post, lines, height }, y, edge) {
    p.textSize(theme.note);
    const box = { x: PAD, y, width: p.width - 2 * PAD, height };
    const lineHeight = theme.note * LINE;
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
    const top = Math.max(y, edge); // the part under the bar takes no taps
    if (matches(post) && top < y + height) {
      const action = () => { post.revealed = !post.revealed; };
      state.hits.push({ ...box, y: top, height: y + height - top, action });
    }
  }

  // The posts repeat without a seam: after the last one the first comes again.
  // They are placed from the top of the canvas, not from the bar, so opening or
  // closing the filter does not move them.
  function drawFeed(p, edge) {
    const layout = feedLayout(p);
    let y = -(((state.scroll % state.lap) + state.lap) % state.lap);
    for (let index = 0; y < p.height; index = (index + 1) % layout.length) {
      if (y + layout[index].height > edge) {
        drawPost(p, layout[index], y, edge);
      }
      y += layout[index].height + GAP;
    }
  }

  // The bar stands on the paper; the feed comes out from under it and goes on
  // below the canvas, fading at both ends as a feed scrolled on a phone does.
  function fadeEdges(p, edge) {
    const step = FADE / FADE_STEPS;
    p.noStroke();
    p.fill(theme.paper);
    p.rect(0, 0, p.width, edge);
    for (let index = 1; index <= FADE_STEPS; index += 1) {
      p.fill(tint(p, theme.paper, (255 * index) / FADE_STEPS));
      p.rect(0, edge + FADE - index * step, p.width, step + 1);
      p.rect(0, p.height - FADE + (index - 1) * step, p.width, step + 1);
    }
  }

  function draw(p) {
    p.clear();
    state.hits = [];
    moveFeed(p);
    state.bar += (barHeight(p) - state.bar) * ease();
    const edge = PAD + state.bar + PAD / 2;
    drawFeed(p, edge);
    fadeEdges(p, edge);
    if (state.open) {
      drawQuestion(p);
    } else {
      drawAddButton(p);
    }
  }

  // Input and lifecycle.

  function hitAt(event, canvas) {
    const box = canvas.getBoundingClientRect();
    const x = event.clientX - box.left;
    const y = event.clientY - box.top;
    return state.hits.findLast((hit) => x >= hit.x && x <= hit.x + hit.width && y >= hit.y && y <= hit.y + hit.height);
  }

  // A hidden or faint sketch takes no input (pauseWhenHidden).
  function onKey(p, event) {
    if (event.ctrlKey || event.metaKey || event.altKey || !state.active) {
      return;
    }
    const answer = KEYS[event.key.toLowerCase()];
    if (event.key === "Enter" || event.key === " ") {
      nextQuestion(p);
    } else if (event.key === "Escape") {
      removeFilter();
    } else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      state.target = stepFrom(p, state.target, event.key === "ArrowDown" ? 1 : -1);
    } else if (answer) {
      toggle(p, answer);
    } else {
      return;
    }
    hold(p);
    event.preventDefault();
  }

  // Drawing stops while the sketch cannot be seen: the header has faded out
  // (style.css), the sheet covers it with its background or it is scrolled away.
  // Where the header fades, the sheet has no background and covers nothing.
  function pauseWhenHidden(p) {
    const box = container.getBoundingClientRect();
    const covered = sheet.getBoundingClientRect().top <= box.top
      && getComputedStyle(sheet).backgroundColor !== TRANSPARENT;
    const opacity = Number(getComputedStyle(header).opacity);
    const hidden = box.bottom <= 0 || covered || opacity === 0;
    if (hidden && p.isLooping()) {
      p.noLoop();
    } else if (!hidden && !p.isLooping()) {
      p.loop();
    }
    state.active = !hidden && opacity >= ACTIVE_OPACITY;
    // A finger on the active sketch drags the feed; on a faint or hidden one, the page.
    p.canvas.style.touchAction = state.active ? "pinch-zoom" : "auto";
  }

  // A press that moves drags the feed, and one that does not is a tap.
  function listenPointer(p, canvas) {
    canvas.addEventListener("pointerdown", (event) => {
      state.drag = state.active ? { y: event.clientY, scroll: state.scroll, moved: false } : null;
      state.dragged = false;
      canvas.setPointerCapture(event.pointerId);
    });
    canvas.addEventListener("pointermove", (event) => {
      canvas.style.cursor = state.active && hitAt(event, canvas) ? "pointer" : "default";
      if (state.drag && (state.drag.moved || Math.abs(event.clientY - state.drag.y) > DRAG_SLOP)) {
        state.drag.moved = true;
        state.scroll = state.target = state.drag.scroll + state.drag.y - event.clientY;
        hold(p);
      }
    });
    // A drag ends with the nearest post moving to the middle.
    const release = () => {
      state.dragged = Boolean(state.drag?.moved);
      state.drag = null;
      if (state.dragged) {
        state.target = snap(p, state.scroll);
      }
    };
    canvas.addEventListener("pointerup", release);
    canvas.addEventListener("pointercancel", release);
    canvas.addEventListener("click", (event) => {
      if (state.active && !state.dragged) {
        hitAt(event, canvas)?.action();
        hold(p);
      }
    });
  }

  // The wheel moves the feed only once the sketch has focus, so that the page
  // still scrolls under a pointer that merely rests on the sketch.
  function listenWheel(p, canvas) {
    canvas.addEventListener("wheel", (event) => {
      if (state.active && document.activeElement === canvas) {
        event.preventDefault();
        scrollFeed(p, event.deltaY * [1, theme.note * LINE, p.height][event.deltaMode]);
      }
    }, { passive: false });
  }

  function listen(p) {
    const canvas = p.canvas;
    canvas.tabIndex = 0;
    canvas.setAttribute("role", "img");
    canvas.setAttribute("aria-label", LABEL);
    listenPointer(p, canvas);
    listenWheel(p, canvas);
    // The sticky header never leaves the window, so the browser does not scroll
    // to a faded or covered sketch that takes focus; the sketch does.
    canvas.addEventListener("focus", () => {
      if (!state.active && canvas.matches(":focus-visible")) {
        scrollTo({ top: 0 });
      }
    });
    canvas.addEventListener("keydown", (event) => onKey(p, event));
    darkMode.addEventListener("change", () => { theme = readTheme(); });
    // The fade follows the scroll only once the browser updates its animations,
    // after the scroll event and before the next animation frame.
    addEventListener("scroll", () => requestAnimationFrame(() => pauseWhenHidden(p)), { passive: true });
    pauseWhenHidden(p);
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
      state.scroll = state.target = centred(p, 0, 0);
      listen(p);
    };
    p.draw = () => draw(p);
    // Showing or hiding a phone's address bar resizes the window, not the sketch.
    p.windowResized = () => {
      pauseWhenHidden(p);
      if (container.clientWidth === p.width && container.clientHeight === p.height) {
        return;
      }
      const { index } = nearest(p, state.target);
      p.resizeCanvas(container.clientWidth, container.clientHeight);
      state.scroll = state.target = centred(p, index, 0); // the same post, in the middle again
    };
  }, container);
})();
