import { describe, expect, it } from "vitest";

import { INERT_CONTENT_STATE } from "../src/content/index.js";
import {
  FIXTURE_CANARY_MARKER_ID,
  FIXTURE_CANARY_MARKER_TEXT,
  FIXTURE_LOOPBACK_HOST,
  FIXTURE_LOOPBACK_PORT,
  FIXTURE_LOOPBACK_PROTOCOL,
  isAllowedFixtureLocation,
  mountInertFixtureCanary,
  type FixtureDocumentLike,
  type FixtureElementLike,
} from "./fixtures/fixtureCanary.js";

interface RecordedElement extends FixtureElementLike {
  readonly tagName: string;
  readonly attributes: Record<string, string>;
  readonly children: unknown[];
}

function createWriteOnlyDocument(): {
  readonly doc: FixtureDocumentLike;
  readonly rootAttributes: Record<string, string>;
  readonly appended: RecordedElement[];
} {
  const rootAttributes: Record<string, string> = {};
  const appended: RecordedElement[] = [];

  const rootElement: FixtureElementLike = {
    setAttribute(name: string, value: string): void {
      rootAttributes[name] = value;
    },
    appendChild(node: unknown): unknown {
      appended.push(node as RecordedElement);
      return node;
    },
  };

  const doc: FixtureDocumentLike = {
    documentElement: rootElement,
    body: rootElement,
    createElement(tagName: string): FixtureElementLike {
      const attributes: Record<string, string> = {};
      const children: unknown[] = [];
      const el: RecordedElement = {
        tagName,
        attributes,
        children,
        setAttribute(name: string, value: string): void {
          attributes[name] = value;
        },
        appendChild(node: unknown): unknown {
          children.push(node);
          return node;
        },
      };
      return el;
    },
    createTextNode(data: string): unknown {
      return { text: data };
    },
  };

  return { doc, rootAttributes, appended };
}

describe("Isolated Safari fixture route test inputs @task-020a @REQ-SITE-CHOICE", () => {
  it("mounts inert marker strictly on 127.0.0.1:41973 without reading page content @task-020a @REQ-SITE-CHOICE", () => {
    expect(INERT_CONTENT_STATE.mode).toBe("inert");
    expect(INERT_CONTENT_STATE.extracting).toBe(false);

    const { doc, rootAttributes, appended } = createWriteOnlyDocument();
    const result = mountInertFixtureCanary(
      {
        protocol: FIXTURE_LOOPBACK_PROTOCOL,
        hostname: FIXTURE_LOOPBACK_HOST,
        port: FIXTURE_LOOPBACK_PORT,
      },
      doc,
    );

    expect(result).toEqual({
      mounted: true,
      readPageContent: false,
      markerText: FIXTURE_CANARY_MARKER_TEXT,
    });
    expect(rootAttributes["data-unpolar-fixture-loaded"]).toBe("inert");
    expect(appended).toHaveLength(1);
    expect(appended[0]?.attributes["id"]).toBe(FIXTURE_CANARY_MARKER_ID);
    expect(appended[0]?.attributes["role"]).toBe("status");
    expect(appended[0]?.children).toEqual([{ text: FIXTURE_CANARY_MARKER_TEXT }]);
  });

  it("refuses to mount on non-loopback hosts, HTTPS origins, or wrong ports @task-020a @REQ-SITE-CHOICE", () => {
    const disallowed = [
      { protocol: "https:", hostname: "x.com", port: "" },
      { protocol: "https:", hostname: "127.0.0.1", port: "41973" },
      { protocol: "http:", hostname: "0.0.0.0", port: "41973" },
      { protocol: "http:", hostname: "localhost", port: "41973" },
      { protocol: "http:", hostname: "127.0.0.1", port: "8080" },
    ];
    for (const loc of disallowed) {
      expect(isAllowedFixtureLocation(loc)).toBe(false);
      const { doc, appended } = createWriteOnlyDocument();
      const result = mountInertFixtureCanary(loc, doc);
      expect(result.mounted).toBe(false);
      expect(appended).toHaveLength(0);
    }
  });
});
