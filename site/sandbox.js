"use strict";

// An impression of unpolar, not the app. You add a filter, a question in your
// words, pick the answers that dim a post, and the made-up posts the pretend
// model answers that way frost over; tap one to show it again. The feed is a
// flat picker, as the time picker on iOS without the drum: rows of one height
// that move a tick at a time, by themselves or by a drag, the wheel or the
// arrows, and always stop with one post in a frame in the middle; after the last
// post comes the first again. The colours, the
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
  const STEP_MS = 3200; // the feed moves on one row by itself this often
  const SNAP_MS = 200; // once the wheel has stopped this long, the nearest row moves to the middle
  const FLING_MS = 250; // a released drag goes on as far as its speed takes it in this time
  const MAX_FLING = 4; // rows, at most
  const ROW_FADE = 0.5; // how much fainter a row is for each row it is from the middle
  const FAINTEST = 0.2;
  const FRAME_OUT = 3; // px the middle's frame stands out from the post in it
  const FRAME_ALPHA = 200;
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
    // The row in the middle, in rows: row k shows post k modulo the posts, so
    // the feed has no end. A whole number when the feed stands still.
    scroll: 0,
    target: 0, // the row the feed is moving to
    nextStep: STEP_MS,
    snapAt: null, // when the nearest row moves to the middle after the wheel
    active: true, // whether the sketch takes input (pauseWhenHidden)
    drag: null,
    dragged: false,
    layout: null,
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

  // The wheel moves the feed freely; once it stops, the nearest row snaps in.
  function wheelFeed(p, px) {
    state.target += px / feedLayout(p).pitch;
    state.snapAt = p.millis() + SNAP_MS;
    hold(p);
  }

  // A tick on (by 1) or back (by -1) from the row the feed is moving to.
  function tick(p, by) {
    state.target = Math.round(state.target) + by;
    hold(p);
  }

  // The feed ticks on by itself, unless motion is reduced, and eases to its row.
  function moveFeed(p) {
    const now = p.millis();
    if (!reduceMotion.matches && now >= state.nextStep) {
      state.target = Math.round(state.target) + 1;
      state.nextStep = now + STEP_MS;
    }
    if (state.snapAt !== null && now >= state.snapAt) {
      state.target = Math.round(state.target);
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
    p.noStroke();
    p.fill(theme.muted);
    p.textAlign(p.LEFT, p.CENTER);
    if (PAD + width + 2 * GAP + p.textWidth(hint) < p.width - PAD) {
      p.text(hint, PAD + width + 2 * GAP, PAD + height / 2);
    } else {
      p.text(hint, PAD, PAD + height + PAD + theme.note * LINE / 2); // the bar's room has space below
    }
    p.textAlign(p.LEFT, p.TOP);
  }

  // The question wraps clear of the ↻ and × buttons drawQuestion puts beside it.
  function questionLines(p, question = QUESTIONS[state.question]) {
    const buttons = pillWidth(p, "↻") + pillWidth(p, "×") + 2 * GAP;
    p.textSize(theme.text);
    p.textStyle(p.BOLD);
    const lines = wrap(p, question, p.width - 2 * PAD - buttons);
    p.textStyle(p.NORMAL);
    return lines;
  }

  // The bar keeps the room of its tallest question, open or closed, so the
  // feed's window and its middle stay put when the filter opens or closes.
  function barHeight(p) {
    const lines = Math.max(...QUESTIONS.map((question) => questionLines(p, question).length));
    return lines * theme.text * LINE + PAD / 2 + pillHeight();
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

  function verdict(p, post, box, focus) {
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
    p.fill(tint(p, theme.muted, 255 * focus));
    p.textAlign(p.RIGHT, p.TOP);
    p.text(label, box.x + box.width - INSET, box.y + INSET);
    p.textAlign(p.LEFT, p.TOP);
  }

  // The picker at the canvas's size: each post's lines, one row height for all,
  // as tall as the longest post, the bar's lower edge and the window's middle.
  // Measured again when the canvas or the text size changes.
  function feedLayout(p) {
    const key = `${p.width} ${p.height} ${theme.note}`;
    if (state.layoutKey !== key) {
      const edge = PAD + barHeight(p) + PAD / 2;
      p.textSize(theme.note);
      p.textStyle(p.NORMAL);
      const lines = state.posts.map((post) => wrap(p, post.text, p.width - 2 * PAD - 2 * INSET));
      const row = 2 * INSET + theme.note * LINE * (Math.max(...lines.map((each) => each.length)) + 1);
      state.layout = { lines, row, pitch: row + GAP, edge, middle: (edge + p.height) / 2 };
      state.layoutKey = key;
    }
    return state.layout;
  }

  // How clearly a row shows: whole in the middle, fainter each row away.
  function focusOf(distance) {
    return Math.max(FAINTEST, 1 - Math.abs(distance) * ROW_FADE);
  }

  // A tap on the row in the middle shows or dims its post; on another row it
  // moves that row to the middle.
  function rowAction(p, row, post) {
    if (Math.abs(row - state.scroll) >= 0.5) {
      return () => tick(p, row - Math.round(state.target));
    }
    return matches(post) ? () => { post.revealed = !post.revealed; } : null;
  }

  function drawPost(p, row, y) {
    const { lines, row: height, edge } = feedLayout(p);
    const index = ((row % state.posts.length) + state.posts.length) % state.posts.length;
    const post = state.posts[index];
    const focus = focusOf(row - state.scroll);
    const box = { x: PAD, y, width: p.width - 2 * PAD, height };
    const lineHeight = theme.note * LINE;
    p.textSize(theme.note);
    p.stroke(tint(p, theme.accent, 70 * focus));
    p.strokeWeight(1);
    p.fill(tint(p, theme.accent, 14 * focus));
    p.rect(box.x, box.y, box.width, box.height, RADIUS);
    const alpha = 255 * (1 - FADED_TEXT * post.dim) * focus;
    p.noStroke();
    p.textStyle(p.BOLD);
    p.fill(tint(p, theme.muted, alpha));
    p.text(post.author, box.x + INSET, y + INSET);
    p.textStyle(p.NORMAL);
    p.fill(tint(p, theme.ink, alpha));
    lines[index].forEach((line, at) => p.text(line, box.x + INSET, y + INSET + lineHeight * (at + 1)));
    frost(p, post, box);
    verdict(p, post, box, focus);
    const top = Math.max(y, edge); // the part under the bar takes no taps
    const action = rowAction(p, row, post);
    if (action && top < y + height) {
      state.hits.push({ ...box, y: top, height: y + height - top, action });
    }
  }

  // The rows the window shows, around the row in the middle.
  function drawFeed(p) {
    const { row, pitch, middle, edge } = feedLayout(p);
    const first = Math.floor(state.scroll - (middle - edge) / pitch) - 1;
    const last = Math.ceil(state.scroll + (p.height - middle) / pitch) + 1;
    for (let at = first; at <= last; at += 1) {
      drawPost(p, at, middle - row / 2 + (at - state.scroll) * pitch);
    }
  }

  // The frame of the middle, which the rows move through, as a picker's band.
  function drawFrame(p) {
    const { row, middle } = feedLayout(p);
    p.noFill();
    p.stroke(tint(p, theme.accent, FRAME_ALPHA));
    p.strokeWeight(1.5);
    const width = p.width - 2 * PAD + 2 * FRAME_OUT;
    p.rect(PAD - FRAME_OUT, middle - row / 2 - FRAME_OUT, width, row + 2 * FRAME_OUT, RADIUS + FRAME_OUT);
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
    drawFeed(p);
    fadeEdges(p, feedLayout(p).edge);
    drawFrame(p);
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
      tick(p, event.key === "ArrowDown" ? 1 : -1);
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
  function startDrag(event) {
    const drag = { y: event.clientY, scroll: state.scroll, moved: false, at: event.timeStamp, speed: 0 };
    state.drag = state.active ? drag : null;
    state.dragged = false;
  }

  // The rows follow the finger; speed is in rows per ms.
  function dragTo(p, event) {
    const drag = state.drag;
    if (!drag || (!drag.moved && Math.abs(event.clientY - drag.y) <= DRAG_SLOP)) {
      return;
    }
    const scroll = drag.scroll + (drag.y - event.clientY) / feedLayout(p).pitch;
    drag.speed = (scroll - state.scroll) / Math.max(1, event.timeStamp - drag.at);
    drag.at = event.timeStamp;
    drag.moved = true;
    state.scroll = state.target = scroll;
    hold(p);
  }

  // Let go, the feed flings on as far as its speed takes it in FLING_MS, unless
  // the finger stood still first, and stops on the nearest row.
  function endDrag(event) {
    state.dragged = Boolean(state.drag?.moved);
    if (state.dragged) {
      const speed = event.timeStamp - state.drag.at > FLING_MS / 2 ? 0 : state.drag.speed;
      state.target = Math.round(state.scroll + Math.max(-MAX_FLING, Math.min(MAX_FLING, speed * FLING_MS)));
    }
    state.drag = null;
  }

  function listenPointer(p, canvas) {
    canvas.addEventListener("pointerdown", (event) => {
      startDrag(event);
      canvas.setPointerCapture(event.pointerId);
    });
    canvas.addEventListener("pointermove", (event) => {
      canvas.style.cursor = state.active && hitAt(event, canvas) ? "pointer" : "default";
      dragTo(p, event);
    });
    canvas.addEventListener("pointerup", endDrag);
    canvas.addEventListener("pointercancel", endDrag);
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
        wheelFeed(p, event.deltaY * [1, theme.note * LINE, p.height][event.deltaMode]);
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
      listen(p);
    };
    p.draw = () => draw(p);
    // Showing or hiding a phone's address bar resizes the window, not the sketch.
    p.windowResized = () => {
      pauseWhenHidden(p);
      if (container.clientWidth === p.width && container.clientHeight === p.height) {
        return;
      }
      p.resizeCanvas(container.clientWidth, container.clientHeight);
    };
  }, container);
})();
