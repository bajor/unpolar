/**
 * Lightweight accessibility-tree DOM harness and locale loader for task 039 popup tests (no jsdom, REL-01).
 */

import { type SiteCatalog, decodeSiteCatalogObject } from "@unpolar/shared-contracts";

import type { ExtensionI18nApi } from "../../src/browserApi.js";
import enMessages from "../../static/_locales/en/messages.json" with { type: "json" };
import plMessages from "../../static/_locales/pl/messages.json" with { type: "json" };

const FIXTURE_CATALOG_RAW = {
  schema: 1,
  sites: [
    {
      siteId: "alpha-feed",
      name: "Alpha Feed",
      matches: [
        {
          pattern: "https://alpha.example/*",
          registrableDomain: "alpha.example",
          canonicalDomain: "alpha.example",
        },
      ],
      reads: ["post text"],
    },
    {
      siteId: "beta-posts",
      name: "Beta Posts",
      matches: [
        {
          pattern: "https://beta.example/*",
          registrableDomain: "beta.example",
          canonicalDomain: "beta.example",
        },
      ],
      reads: ["post captions"],
    },
  ],
} as const;

export function loadFixtureCatalog(): SiteCatalog {
  const res = decodeSiteCatalogObject(FIXTURE_CATALOG_RAW);
  if (!res.ok) throw new Error(`Invalid fixture catalog: ${res.error.code}`);
  return res.value;
}

interface RawLocaleEntry {
  readonly message: string;
  readonly placeholders?: Readonly<Record<string, { readonly content: string }>>;
}

export function loadLocaleI18n(locale: "en" | "pl"): ExtensionI18nApi {
  const raw = (locale === "en" ? enMessages : plMessages) as Readonly<
    Record<string, RawLocaleEntry>
  >;
  return {
    getMessage(key: string, substitutions?: string | readonly string[]): string {
      const entry = raw[key];
      if (entry === undefined) return "";
      const subs =
        substitutions === undefined
          ? []
          : typeof substitutions === "string"
            ? [substitutions]
            : [...substitutions];
      let text = entry.message;
      if (entry.placeholders !== undefined) {
        for (const [phName, phDef] of Object.entries(entry.placeholders)) {
          const match = /^\$(\d+)$/.exec(phDef.content);
          if (match !== null) {
            const idx = Number(match[1]) - 1;
            text = text.replaceAll(`$${phName.toUpperCase()}$`, subs[idx] ?? "");
          }
        }
      }
      return text;
    },
  };
}

export class TestElement {
  readonly tagName: string;
  id = "";
  className = "";
  type = "";
  checked = false;
  disabled = false;
  hidden = false;
  private _textContent = "";
  readonly attributes = new Map<string, string>();
  readonly childNodes: TestElement[] = [];
  readonly listeners = new Map<string, (() => void)[]>();
  private readonly owner: TestDocument;

  constructor(owner: TestDocument, tagName: string) {
    this.owner = owner;
    this.tagName = tagName.toLowerCase();
  }

  get textContent(): string {
    if (this.childNodes.length === 0) return this._textContent;
    return `${this._textContent}${this.childNodes.map((c) => c.textContent).join("")}`;
  }

  set textContent(val: string) {
    this._textContent = val;
    this.childNodes.length = 0;
  }

  setAttribute(name: string, value: string): void {
    if (name === "id") this.id = value;
    this.attributes.set(name, value);
  }

  getAttribute(name: string): string | null {
    if (name === "id") return this.id.length > 0 ? this.id : null;
    return this.attributes.get(name) ?? null;
  }

  appendChild(child: TestElement): TestElement {
    this.childNodes.push(child);
    return child;
  }

  containsDescendant(target: TestElement | null): boolean {
    if (target === null) return false;
    if (this === target) return true;
    return this.childNodes.some((child) => child.containsDescendant(target));
  }

  replaceChildren(...nodes: TestElement[]): void {
    if (this.owner.activeElement !== null && this.containsDescendant(this.owner.activeElement)) {
      this.owner.activeElement = null;
    }
    this.childNodes.length = 0;
    this._textContent = "";
    this.childNodes.push(...nodes);
  }

  addEventListener(event: string, listener: () => void): void {
    const existing = this.listeners.get(event) ?? [];
    existing.push(listener);
    this.listeners.set(event, existing);
  }

  focus(): void {
    if (this.disabled) return;
    this.owner.activeElement = this;
  }

  toggleFromUser(): void {
    if (this.disabled) return;
    this.focus();
    this.checked = !this.checked;
    for (const listener of this.listeners.get("change") ?? []) {
      listener();
    }
  }
}

export class TestDocument {
  activeElement: TestElement | null = null;
  readonly root: TestElement;
  readonly heading: TestElement;
  readonly status: TestElement;
  readonly content: TestElement;

  constructor() {
    this.root = new TestElement(this, "main");
    this.root.className = "popup-root";
    this.root.setAttribute("data-state", "no-sites");
    this.heading = new TestElement(this, "h1");
    this.heading.id = "popup-heading";
    this.heading.className = "popup-heading";
    this.status = new TestElement(this, "p");
    this.status.id = "popup-status";
    this.status.className = "popup-status";
    this.status.setAttribute("role", "status");
    this.content = new TestElement(this, "div");
    this.content.id = "popup-content";
    this.content.className = "popup-content";
    this.content.hidden = true;
    this.root.appendChild(this.heading);
    this.root.appendChild(this.status);
    this.root.appendChild(this.content);
  }

  createElement(tag: string): TestElement {
    return new TestElement(this, tag);
  }

  getElementById(id: string): TestElement | null {
    return this.findAll((el) => el.id === id)[0] ?? null;
  }

  querySelector(selector: string): TestElement | null {
    if (selector === ".popup-root") return this.root;
    const attrMatch = /^\[([a-zA-Z0-9_-]+)="([^"]*)"\]$/.exec(selector);
    if (attrMatch !== null) {
      const [, attr, val] = attrMatch;
      if (attr !== undefined && val !== undefined) {
        return this.findAll((el) => el.getAttribute(attr) === val)[0] ?? null;
      }
    }
    return null;
  }

  findAll(predicate: (el: TestElement) => boolean): TestElement[] {
    const out: TestElement[] = [];
    const visit = (node: TestElement): void => {
      if (predicate(node)) out.push(node);
      for (const child of node.childNodes) visit(child);
    };
    visit(this.root);
    return out;
  }

  accessibleControls(): readonly {
    readonly id: string;
    readonly tag: string;
    readonly role: string | null;
    readonly name: string;
    readonly checked: boolean;
    readonly disabled: boolean;
    readonly busy: boolean;
  }[] {
    const interactiveTags = new Set(["input", "button", "select", "textarea", "a"]);
    return this.findAll(
      (el) =>
        !el.hidden &&
        (interactiveTags.has(el.tagName) ||
          el.getAttribute("role") === "switch" ||
          el.getAttribute("role") === "button"),
    ).map((el) => ({
      id: el.id,
      tag: el.tagName,
      role: el.getAttribute("role"),
      name: el.getAttribute("aria-label") ?? el.textContent,
      checked: el.checked,
      disabled: el.disabled,
      busy: el.getAttribute("aria-busy") === "true",
    }));
  }

  allVisibleText(): string {
    const parts: string[] = [];
    const visit = (node: TestElement): void => {
      if (node.hidden) return;
      if (node.childNodes.length === 0) {
        if (node.textContent.trim().length > 0) parts.push(node.textContent.trim());
        return;
      }
      for (const child of node.childNodes) visit(child);
    };
    visit(this.root);
    return parts.join("\n");
  }
}
