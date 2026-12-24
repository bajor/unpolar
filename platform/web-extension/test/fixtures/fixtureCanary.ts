/**
 * Inert test-only fixture content script companion (Task 020a, B1).
 *
 * Packaged exclusively into Debug/Test builds via `build/web-extension-fixture/`
 * and rejected from Release bundles by SITE-01 and REL-01.
 *
 * Reads zero page DOM content, sends zero network or native messages, and emits
 * one write-only accessibility-visible status marker when running on the isolated
 * loopback fixture origin (`127.0.0.1:41973`).
 */

export const FIXTURE_LOOPBACK_PROTOCOL = "http:";
export const FIXTURE_LOOPBACK_HOST = "127.0.0.1";
export const FIXTURE_LOOPBACK_PORT = "41973";
export const FIXTURE_CANARY_MARKER_ID = "unpolar-fixture-canary-status";
export const FIXTURE_CANARY_MARKER_TEXT = "unpolar-fixture-inert-loaded";

export interface FixtureLocationLike {
  readonly protocol: string;
  readonly hostname: string;
  readonly port: string;
}

export interface FixtureElementLike {
  setAttribute(name: string, value: string): void;
  appendChild(node: unknown): unknown;
}

export interface FixtureDocumentLike {
  readonly documentElement: FixtureElementLike | null;
  readonly body: FixtureElementLike | null;
  createElement(tagName: string): FixtureElementLike;
  createTextNode(data: string): unknown;
}

export interface FixtureMountResult {
  readonly mounted: boolean;
  readonly readPageContent: false;
  readonly markerText: string | null;
}

/** Return true strictly for the isolated loopback fixture endpoint. */
export function isAllowedFixtureLocation(location: FixtureLocationLike): boolean {
  return (
    location.protocol === FIXTURE_LOOPBACK_PROTOCOL &&
    location.hostname === FIXTURE_LOOPBACK_HOST &&
    location.port === FIXTURE_LOOPBACK_PORT
  );
}

/**
 * Mount a write-only inert marker on the isolated fixture origin without reading
 * any page text, DOM nodes, cookies, or storage.
 */
export function mountInertFixtureCanary(
  location: FixtureLocationLike,
  doc: FixtureDocumentLike,
): FixtureMountResult {
  if (!isAllowedFixtureLocation(location)) {
    return Object.freeze({
      mounted: false,
      readPageContent: false,
      markerText: null,
    });
  }
  const container = doc.body ?? doc.documentElement;
  if (container === null) {
    return Object.freeze({
      mounted: false,
      readPageContent: false,
      markerText: null,
    });
  }
  doc.documentElement?.setAttribute("data-unpolar-fixture-loaded", "inert");
  const marker = doc.createElement("p");
  marker.setAttribute("id", FIXTURE_CANARY_MARKER_ID);
  marker.setAttribute("role", "status");
  marker.setAttribute("data-unpolar-fixture-loaded", "inert");
  marker.appendChild(doc.createTextNode(FIXTURE_CANARY_MARKER_TEXT));
  container.appendChild(marker);
  return Object.freeze({
    mounted: true,
    readPageContent: false,
    markerText: FIXTURE_CANARY_MARKER_TEXT,
  });
}

if (typeof window !== "undefined" && typeof document !== "undefined") {
  mountInertFixtureCanary(window.location, document);
}
