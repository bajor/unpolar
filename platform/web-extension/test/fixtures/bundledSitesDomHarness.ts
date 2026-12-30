/**
 * Minimal synthetic DOM fixture harness for Task 045a bundled site plugin behavioral tests.
 */

import type {
  ObservationIntersectionEntryLike,
  ObservationObserverFactories,
} from "@unpolar/content-filtering/Composition";

interface MinimalNode {
  readonly nodeType: number;
  readonly nodeValue?: string;
  readonly tagName?: string;
  readonly childNodes: MinimalNode[];
  parentElement: MinimalElement | null;
}

class MinimalText implements MinimalNode {
  readonly nodeType = 3;
  readonly childNodes: MinimalNode[] = [];
  parentElement: MinimalElement | null = null;
  private readonly onRead: () => void;
  private readonly rawValue: string;

  constructor(value: string, onRead: () => void) {
    this.rawValue = value;
    this.onRead = onRead;
  }

  get nodeValue(): string {
    this.onRead();
    return this.rawValue;
  }

  get textContent(): string {
    this.onRead();
    return this.rawValue;
  }
}

class MinimalElement implements MinimalNode {
  readonly nodeType = 1;
  readonly tagName: string;
  readonly childNodes: MinimalNode[] = [];
  private readonly attrMap = new Map<string, string>();
  parentElement: MinimalElement | null = null;
  isConnected = true;

  constructor(tagName: string, attrs: Readonly<Record<string, string>> = {}) {
    this.tagName = tagName.toUpperCase();
    for (const [k, v] of Object.entries(attrs)) {
      this.attrMap.set(k.toLowerCase(), v);
    }
  }

  get attributes(): readonly { readonly name: string; readonly value: string }[] {
    return [...this.attrMap.entries()].map(([name, value]) => ({ name, value }));
  }

  append(...nodes: MinimalNode[]): this {
    for (const n of nodes) {
      n.parentElement = this;
      this.childNodes.push(n);
    }
    return this;
  }

  getAttribute(name: string): string | null {
    return this.attrMap.get(name.toLowerCase()) ?? null;
  }

  setAttribute(name: string, value: string): void {
    this.attrMap.set(name.toLowerCase(), value);
  }

  removeAttribute(name: string): void {
    this.attrMap.delete(name.toLowerCase());
  }

  hasAttribute(name: string): boolean {
    return this.attrMap.has(name.toLowerCase());
  }

  get children(): MinimalElement[] {
    return this.childNodes.filter((n): n is MinimalElement => n instanceof MinimalElement);
  }

  get firstElementChild(): MinimalElement | null {
    return this.children[0] ?? null;
  }

  get textContent(): string {
    return this.childNodes
      .map((child) =>
        child instanceof MinimalText || child instanceof MinimalElement ? child.textContent : "",
      )
      .join("");
  }

  matches(selectorList: string): boolean {
    return selectorList
      .split(",")
      .map((part) => part.trim())
      .filter((part) => part.length > 0)
      .some((sel) => this.matchesCompound(sel));
  }

  private matchesCompound(selector: string): boolean {
    const parts = selector.split(/\s+/).filter(Boolean);
    const last = parts[parts.length - 1];
    if (last === undefined || !this.matchesSimple(last)) return false;
    if (parts.length === 1) return true;
    let cursor = this.parentElement;
    let idx = parts.length - 2;
    while (cursor !== null && idx >= 0) {
      const targetPart = parts[idx];
      if (targetPart !== undefined && cursor.matchesSimple(targetPart)) {
        idx -= 1;
      }
      cursor = cursor.parentElement;
    }
    return idx < 0;
  }

  private matchesSimple(simple: string): boolean {
    let rest = simple;
    const tagMatch = /^[a-z][a-z0-9]*/i.exec(rest);
    if (tagMatch !== null) {
      if (this.tagName !== tagMatch[0].toUpperCase()) return false;
      rest = rest.slice(tagMatch[0].length);
    }
    const classRe = /\.([a-zA-Z0-9_-]+)/g;
    let classMatch: RegExpExecArray | null;
    const classList = (this.getAttribute("class") ?? "").split(/\s+/).filter(Boolean);
    while ((classMatch = classRe.exec(rest)) !== null) {
      const cls = classMatch[1];
      if (cls !== undefined && !classList.includes(cls)) return false;
    }
    const attrRe = /\[([a-zA-Z0-9_-]+)(?:(\*?=)"([^"]*)")?\]/g;
    let attrMatch: RegExpExecArray | null;
    while ((attrMatch = attrRe.exec(rest)) !== null) {
      const attrName = attrMatch[1];
      const op = attrMatch[2];
      const expected = attrMatch[3];
      if (attrName === undefined) continue;
      const actual = this.getAttribute(attrName);
      if (actual === null) return false;
      if (op === "=" && actual !== expected) return false;
      if (op === "*=" && (expected === undefined || !actual.includes(expected))) return false;
    }
    return true;
  }

  closest(selector: string): MinimalElement | null {
    if (this.matches(selector)) return this;
    let cur: MinimalElement | null = this.parentElement;
    while (cur !== null) {
      if (cur.matches(selector)) return cur;
      cur = cur.parentElement;
    }
    return null;
  }

  contains(other: MinimalNode | null): boolean {
    if (other === null) return false;
    if (other === this) return true;
    for (const child of this.childNodes) {
      if (child === other) return true;
      if (child instanceof MinimalElement && child.contains(other)) return true;
    }
    return false;
  }

  querySelectorAll(selector: string): MinimalElement[] {
    const out: MinimalElement[] = [];
    const visit = (node: MinimalElement): void => {
      for (const child of node.childNodes) {
        if (child instanceof MinimalElement) {
          if (child.matches(selector)) out.push(child);
          visit(child);
        }
      }
    };
    visit(this);
    return out;
  }

  querySelector(selector: string): MinimalElement | null {
    return this.querySelectorAll(selector)[0] ?? null;
  }
}

export interface FixtureDom {
  readonly document: Document;
  readonly observerFactories: ObservationObserverFactories;
  readonly triggerVisible: () => void;
  readonly triggerMutation: () => void;
  readonly metrics: {
    readonly textReads: number;
    readonly activeObservers: number;
    readonly addedControls: number;
  };
}

export function buildFixtureDom(
  rootBuilder: (
    el: (
      tag: string,
      attrs?: Readonly<Record<string, string>>,
      ...children: MinimalNode[]
    ) => MinimalElement,
    txt: (value: string) => MinimalText,
  ) => MinimalElement,
  documentUrl = "https://www.instagram.com/",
): FixtureDom {
  let textReads = 0;
  let addedControls = 0;
  const mutObservers = new Set<() => void>();
  const intObservers = new Set<{
    readonly lane: "visible" | "below";
    readonly cb: (entries: readonly ObservationIntersectionEntryLike[]) => void;
    readonly targets: Set<MinimalElement>;
  }>();

  const el = (
    tag: string,
    attrs: Readonly<Record<string, string>> = {},
    ...children: MinimalNode[]
  ): MinimalElement => new MinimalElement(tag, attrs).append(...children);
  const txt = (value: string): MinimalText =>
    new MinimalText(value, () => {
      textReads += 1;
    });

  const body = rootBuilder(el, txt);
  const html = el("html", {}, body);
  const doc = {
    URL: documentUrl,
    body,
    documentElement: html,
    children: [html],
    visibilityState: "visible",
    defaultView: { innerHeight: 800 },
    querySelector: (sel: string) => html.querySelector(sel),
    querySelectorAll: (sel: string) => html.querySelectorAll(sel),
    addEventListener: () => undefined,
    removeEventListener: () => undefined,
    createElement: (tag: string) => {
      addedControls += 1;
      return new MinimalElement(tag);
    },
  } as unknown as Document;

  const observerFactories: ObservationObserverFactories = {
    createMutationObserver(cb) {
      const fn = () => {
        cb([{ type: "childList" }]);
      };
      return {
        observe: () => {
          mutObservers.add(fn);
        },
        disconnect: () => {
          mutObservers.delete(fn);
        },
      };
    },
    createIntersectionObserver(cb, opts) {
      const entry = {
        lane:
          opts?.rootMargin && opts.rootMargin !== "0px" ? ("below" as const) : ("visible" as const),
        cb,
        targets: new Set<MinimalElement>(),
      };
      intObservers.add(entry);
      return {
        observe: (t) => {
          entry.targets.add(t as unknown as MinimalElement);
        },
        unobserve: (t) => {
          entry.targets.delete(t as unknown as MinimalElement);
        },
        disconnect: () => {
          entry.targets.clear();
          intObservers.delete(entry);
        },
      };
    },
  };

  return {
    document: doc,
    observerFactories,
    triggerVisible() {
      for (const obs of [...intObservers]) {
        if (obs.lane !== "visible") continue;
        let idx = 0;
        const entries: ObservationIntersectionEntryLike[] = [...obs.targets].map((target) => {
          const top = idx * 120;
          idx += 1;
          return {
            target: target as unknown as Element,
            isIntersecting: true,
            boundingClientRect: { top, left: 0, bottom: top + 100 },
            rootBounds: { top: 0, left: 0, bottom: 800 },
          };
        });
        if (entries.length > 0) obs.cb(entries);
      }
    },
    triggerMutation() {
      for (const fn of [...mutObservers]) fn();
    },
    metrics: {
      get textReads() {
        return textReads;
      },
      get activeObservers() {
        return mutObservers.size + intObservers.size;
      },
      get addedControls() {
        return addedControls;
      },
    },
  };
}

export function buildSupportedXDom(): FixtureDom {
  return buildFixtureDom((el, txt) =>
    el(
      "body",
      {},
      el(
        "main",
        { "data-testid": "primaryColumn" },
        el(
          "article",
          { "data-testid": "tweet" },
          el(
            "a",
            { href: "/synthetic/status/100001" },
            el("time", { datetime: "2026-12-29T10:00:00Z" }),
          ),
          el(
            "div",
            { "data-testid": "tweetText" },
            txt("Synthetic civic budget transit update on X."),
          ),
        ),
      ),
    ),
  );
}

export function buildBrokenXDom(): FixtureDom {
  return buildFixtureDom((el, txt) =>
    el(
      "body",
      {},
      el("main", { "data-testid": "primaryColumn" }, el("div", {}, txt("Unrecognized markup"))),
    ),
  );
}

export function buildSupportedInstagramDom(): FixtureDom {
  return buildFixtureDom((el, txt) =>
    el(
      "body",
      {},
      el(
        "main",
        {},
        el(
          "article",
          {},
          el("header", {}, el("a", { href: "/synthetic_author/" }, txt("synthetic_author"))),
          el("a", { href: "/p/SYNTH101/" }, el("time", { datetime: "2026-12-29T10:00:00Z" })),
          el("img", { alt: "Synthetic photo" }),
          el("div", { dir: "auto" }, txt("Synthetic neighborhood park cleanup caption.")),
        ),
      ),
    ),
  );
}

export function buildEmptyCaptionInstagramDom(): FixtureDom {
  return buildFixtureDom((el, txt) =>
    el(
      "body",
      {},
      el(
        "main",
        {},
        el(
          "article",
          {},
          el("header", {}, el("a", { href: "/photo_only/" }, txt("photo_only"))),
          el("a", { href: "/p/SYNTHPHOTO1/" }, el("time", { datetime: "2026-12-29T10:00:00Z" })),
          el("img", { alt: "Photo only without caption" }),
        ),
      ),
    ),
  );
}

export function buildBrokenInstagramDom(): FixtureDom {
  return buildFixtureDom((el, txt) =>
    el("body", {}, el("main", {}, el("section", {}, txt("Broken feed markup with no articles")))),
  );
}

export function buildLiveXdsXDom(): FixtureDom {
  return buildFixtureDom(
    (el, txt) =>
      el(
        "body",
        {},
        el(
          "main",
          {},
          el(
            "div",
            { role: "article" },
            el(
              "article",
              { role: "none" },
              el(
                "div",
                { "data-post-avatar": "true" },
                el("img", { src: "https://media.example.invalid/av.jpg" }),
              ),
              el("div", {}, el("a", { href: "/synth_xds/status/9001" }, txt("1h"))),
              el(
                "div",
                { dir: "auto", lang: "en" },
                el("span", {}, txt("Live XDS timeline update")),
              ),
              el(
                "div",
                { role: "group" },
                el("div", { "data-engagement-action": "like" }, el("button", {}, txt("7"))),
              ),
            ),
          ),
        ),
      ),
    "https://x.com/home",
  );
}

export function buildLiveInstagramModalCommentsDom(): FixtureDom {
  return buildFixtureDom(
    (el, txt) =>
      el(
        "body",
        {},
        el(
          "main",
          {},
          el("article", {}, el("img", { src: "https://media.example.invalid/bg.jpg" })),
        ),
        el(
          "div",
          { role: "dialog", "aria-modal": "true" },
          el(
            "article",
            {},
            el("header", {}, el("a", { href: "/synth_ig/" }, txt("synth_ig"))),
            el("img", { src: "https://media.example.invalid/post.jpg" }),
            el(
              "a",
              { href: "/p/MODLIVE1/" },
              el("time", { datetime: "2026-12-30T08:00:00Z" }, txt("1h")),
            ),
            el("h1", {}, txt("Synthetic live modal post caption")),
            el(
              "ul",
              {},
              el(
                "li",
                {},
                el("h3", {}, el("a", { href: "/synth_commenter/" }, txt("synth_commenter"))),
                el(
                  "a",
                  { href: "/p/MODLIVE1/c/18000000000000101/" },
                  el("time", { datetime: "2026-12-30T08:05:00Z" }, txt("5m")),
                ),
                el("span", { dir: "auto" }, txt("Synthetic expanded modal comment")),
              ),
            ),
          ),
        ),
      ),
    "https://www.instagram.com/p/MODLIVE1/",
  );
}
