---
type: ADR
status: Proposed
amends: "0019 (all product code in one monorepo), 0028 (where bundled plugins live and where their identity is written) and 0035 (item 8, publishing no documents, and where the site-document engine lives)"
amended_by: "0044 (R1 bundles only x); 0062 (R1 bundles x and instagram); 0064 (R1 plugins folded into et/unpolar/unpolar); 0068 (et/unpolar/unpolar-sites restored in R1 for x and instagram only; immutable HTTPS releases on github.com/bajor/unpolar-site-releases)"
---
# ADR-0038: Site plugins are their own repository, published on entire.com

**Amended on 2026-11-29 by [ADR-0044](0044-r1-bundles-only-x.md):** R1 bundles only `plugins/x`; `plugins/youtube` is a later site with no release scheduled. The text below is kept as decided then.

**Amended on 2026-12-10 by [ADR-0068](0068-sites-repository-in-r1-and-github-releases.md):**
`et/unpolar/unpolar-sites` is restored from the start of R1 strictly for `SitePlugin` (`VERSION`) and bundled `x` and `instagram` plugins, publishing immutable `vMAJOR.MINOR.0` releases on `github.com/bajor/unpolar-site-releases` consumed over HTTPS in `et/unpolar/unpolar`'s `package.json` / `pnpm-lock.yaml` (zero `features/content-filtering/sites/` in `et/unpolar/unpolar`). Imported site documents, the site-document engine, `documents/`, and `plugins/youtube` remain deferred to R2+.

**Amended on 2026-12-09 by [ADR-0064](0064-architecture-review-hardening.md):**
for R1, the two bundled plugins (`x` and `instagram`) live inside
`et/unpolar/unpolar` under `features/content-filtering/sites/` to avoid
multi-repo lock/CI duplication; extracting `et/unpolar/unpolar-sites` waits
for R2 if imported-site document publishing requires an independent
repository.

**Amended on 2026-12-08 by [ADR-0062](0062-r1-bundles-x-and-instagram.md):**
R1 bundles X and Instagram; this replaces ADR-0044's X-only scope. YouTube
remains unscheduled. Earlier decisions below are historical.

## Context

[ADR-0028](0028-site-plugins-and-site-choice.md) put each bundled site plugin
under `features/content-filtering/sites/<site>`, with its identity written in
the `sites` field of the module registry.
[ADR-0035](0035-imported-site-plugins.md) let the user paste a declarative site
document that one bundled engine reads, and left one decision to the owner in
its item 8: whether the project publishes any documents. Section 2.0 says the
app "shows a link to where site filters are published".

**[user requirement, 2026-11-26]** The product owner asked for the site plugins
"with filters" to be a separate repository, "but also easily pluggable in
entire.com", like the training and inference repositories
([ADR-0036](0036-separate-training-repository.md),
[ADR-0037](0037-inference-repository.md)).

Three facts shape what that can mean:

1. Bundled plugin code must stay inside the signed extension. A registered
   content script runs only packaged files, Manifest V3 removes the string and
   `eval` routes, and App Store guideline 2.5.2 forbids downloaded code that
   changes what the app does **[verified, quoted in ADR-0035]**. A plugin
   repository can therefore be a source the app is built from, never one it
   loads from at run time.
2. Site markup changes without notice
   ([section 18](../18-risks-and-unknowns.md)), so plugins change at another
   rate and for other reasons than the app's settings, storage, consent and
   inference.
3. The R1 backlog already builds observation, the minus and undo controls, the
   OK-sample pool and the bridge as shared `content-filtering` code, and gives
   each plugin only its extraction and identity (tasks 044 to 053).

## Decision

**[user requirement, 2026-11-26; design choice where marked]**

1. **The repository [design choice].** `et/unpolar/unpolar-sites`, on Entire,
   public, Apache-2.0, in TypeScript. It holds:
   - the `SitePlugin` contract, a versioned TypeScript package with its
     `VERSION`;
   - the bundled plugins, one directory each (`plugins/x`, `plugins/youtube`,
     later sites one at a time), each with a `plugin.json` that declares its
     `SiteId`, name, match patterns and what it reads, and with its synthetic
     DOM fixtures and tests;
   - the site-document format of
     [section 6](../06-plugin-architecture.md#the-site-document) in
     machine-readable form (schema, limits and selector grammar) with its
     conformance fixtures: the valid example and one refusal per rule, each
     naming the field and the limit;
   - the site-document engine and its TypeScript validator;
   - the published site documents in `documents/`, each with a fixture page on
     which it extracts at least one item and a passing validation;
   - its own pipeline, hooks, locked generic skills and agent instructions.
2. **A plugin supplies DOM knowledge only [design choice].** It answers which
   pages it matches, which elements are items, each item's bounded text, the
   item's identity and revision, and where on the page an item is dimmed and
   its minus control placed. The host, the product's `content-filtering`
   TypeScript, owns everything else: the inert start and activation,
   observation scheduling, the OK-sample pool, rendering the minus and undo
   controls and dim and reveal, batching, generation checks, content-script
   registration, permission requests and every message to the background. One
   implementation of PAIR-01, REQ-REVEAL-PRECEDENCE and accessible controls
   then serves every bundled plugin and the document engine, and a plugin from
   another repository cannot weaken them: the contract gives it no messaging,
   storage or presentation capability.
3. **How it plugs in [design choice].** The product depends on the plugins
   package through pnpm, pinned to a tag's commit in `pnpm-lock.yaml`, a
   protected lock file. The `sites` field of the `content-filtering` registry
   entry now lists only which plugin IDs the product bundles and in which
   release, and stays protected. `tools/repo gen-sites` reads each listed
   plugin's `plugin.json` at the pinned commit to generate the site catalog and
   the manifest's content-script entries (GEN-01). Bundling a new site is a
   protected change here, and a pin move that changes a plugin's patterns or
   reads shows up as a regenerated catalog and manifest in the same protected
   change. The app's Swift validator for pasted documents stays in
   `filter-settings` and must pass the sites repository's conformance fixtures
   at the pinned commit (SITE-02).
4. **Published on entire.com [user requirement, 2026-11-26].** The project
   publishes site documents in the repository's `documents/` folder. The app's
   link points to that folder's page on entire.com; the user copies a document
   and pastes it, nothing is fetched, and the app keeps no index of documents.
   This answers ADR-0035 item 8. A site document says which elements are read;
   it holds no question, answer, threshold or hiding rule, so publishing
   documents presets no filter (REQ-AGENCY), and the filters stay the user's.
   The app cannot tell where pasted text came from, so its preview states that
   the app checked the document's format and not its origin, instead of saying
   that unpolar did not review it.
5. **Access without an account [verified for reading].** A logged-out Safari
   renders a repository file page in full, including a whole site document,
   measured on 2026-11-27 in
   [M-2026-11-26 experiment 33.14](../measurements/2026-11-26-33-14-documents-page/index.md).
   Two constraints come with it. The link must be a **file page**, whose path
   is `/<project>/<repo>/files/<path>`, and never a trail page, because a
   trail page redirects an anonymous client to `/login`. Copying the text was
   not exercised, so the second half of the pass rule stays **[assumption]**.
   This is separate from `git clone`, which still needs authentication even
   for a public repository ([section 5.1](../05-monorepo.md#51-repository-set)).
   The fallback stays available: if a page turns out to need an account, the
   app's link must point to one that does not, and the owner chooses it
   ([section 18](../18-risks-and-unknowns.md)).
6. **Contributions.** A new document or a plugin change is proposed as an
   Entire trail in that repository; when a plugin needs a host change, one
   trail spans both repositories with one change each
   ([section 17](../17-entire-architecture.md)).
7. **How changes reach users.** A plugin fix reaches users only in an app
   release that moves the pin, because bundled plugins are signed code. A
   published document reaches a user when they paste it, and never changes
   behind them (ADR-0035 item 3).

Rejected:

- **Keeping the plugins in `content-filtering`.** The owner asked for the
  split, and the plugins change for their own reasons (fact 2).
- **Loading plugins from the repository at run time.** Fact 1 forbids it.
- **Fetching documents from entire.com in the app.** The owner chose paste
  (ADR-0035); fetching adds a transport, an update path and a source that can
  answer differently later.
- **Moving the host behaviors into the plugins repository.** They implement
  product requirements, and they speak the message contracts to the background
  and the native extension, which cross Swift and TypeScript and stay in
  `shared/contracts` for ADR-0019's reason.
- **One validator for the app and the extension through JavaScriptCore.** It
  would add a JavaScript runtime to the containing app for one parser. Two
  implementations held to one fixture set is the pattern the CON-01 contracts
  already use.

## Consequences

- [ADR-0019](0019-product-monorepo.md) keeps the monorepo for the host and
  every message contract. The contract the plugins implement is page-side
  TypeScript only.
- ADR-0028's `sites` field keeps its protected role as the list of bundled
  plugins, but a plugin's identity now lives in its `plugin.json`.
- ADR-0035 item 8 is decided, the engine moves to the sites repository, and the
  import preview's statement changes; REQ-IMPORTED-SITES is reworded to match.
- The gate catalog gains stage `S` and
  [section 20.9](../20-enforcement.md#209-the-sites-repository). Plugin and
  engine fixture tests, the document validator's fixtures and the published
  documents' checks run there; the host cases of SITE-01, SITE-02, PERF-04,
  PERF-06 and PAIR-01, GEN-01 and the Safari journeys (SMK-01) stay here.
  TRACE-01 reads the sites repository's REQ tags at the pinned commit.
- R1 depends on this repository: X, YouTube and the document engine ship in R1.

## Verification

Gates SITE-01, SITE-02, GEN-01, PERF-04, PERF-06, PRIV-01, PAIR-01, TRACE-01,
LIC-01 and OSS-01 in [section 20](../20-enforcement.md#203-gate-catalog).
Specification: [section 5.1](../05-monorepo.md#51-repository-set) and
[section 6](../06-plugin-architecture.md). Delivery: groups F, G and J of the
[R1 backlog](../r1-delivery/README.md).
