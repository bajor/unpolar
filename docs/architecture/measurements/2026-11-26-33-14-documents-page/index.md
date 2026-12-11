# M-2026-11-26 experiment 33.14: the documents page without an Entire account

**Experiment:** [33.14](../../33-r1-experiments.md#3314-the-documents-page-without-an-entire-account).
Can a person without an Entire account open a public Entire repository's file
page in Safari and copy a document's text?

**Result: the reading half passes, the copying half is not exercised.** A
logged-out Safari renders a repository's file page in full, including the
complete text of a JSON document, with no account and no cookies. What this
run could not do is perform the copy gesture itself, because the automation
available here cannot tap inside web content.

Captured 2026-11-26 UTC with `curl` from the floor Mac, and extended on
2026-11-27 UTC in Safari on the iOS 26.2 simulator. Inputs and tools:
[M-2026-11-26 harness](../2026-11-26-section-33-harness/index.md).

## 1. What an anonymous HTTP client receives

**[measured]** 2026-11-26, no cookies and no credentials.

| URL | Status | Body |
|---|---|---|
| `https://entire.com/` | 200 | 426,337 bytes, `<title>Entire · The Git forge for agents</title>` |
| `https://entire.com/login` | 200 | 11,358 bytes |
| `https://entire.com/et/unpolar/unpolar-architecture` | 200 | 90,179 bytes, an application shell with no repository name, file list or sign-in text in the HTML |
| `https://entire.com/et/unpolar/-/trails/5` | **307** | redirect to `https://entire.com/login?next=/et/unpolar/-/trails/5` |
| `https://entire.com/explore` | 404 | |

The server distinguishes the two: a trail page refuses an anonymous client
with a redirect, while a repository path returns a shell that renders in the
browser. Deciding what that shell shows needed a browser, which section 2
supplies.

## 2. What a logged-out browser renders

**[measured]** 2026-11-27, Safari on the iOS 26.2 simulator (iPhone Air),
a browser that has never signed in to entire.com, driven with
`simctl openurl` and the address bar.

| Page | What rendered |
|---|---|
| `…/unpolar-architecture` | The repository name, the latest commit `39c9220` with its author and age, a "View all files" button, an activity chart reading 140 commits, and a **"Log in"** button, which is how the screenshot shows the session is anonymous |
| `…/unpolar-architecture/files/docs/specs/site-document.example.json` | The **complete file**, all 19 lines, with line numbers, syntax highlighting, the branch selector set to `main` and the path `docs/specs/site-document.example.json` |

Both screenshots are in [`evidence/`](evidence/). The file chosen is the
`site-document` example itself, which is the format the app's documents link
points at ([ADR-0038](../../adr/0038-site-plugins-repository.md) decision 5),
so this is the real case and not a stand-in.

**[verified] The text is real text, not an image.** Safari offered Reader on
the file page, which it does only for extractable document text, and the
content is laid out as numbered lines rather than a canvas.

### The route

**[verified]** The file path is `/<project>/<repo>/files/<path in the repo>`,
for example
`https://entire.com/et/unpolar/unpolar-architecture/files/docs/specs/site-document.example.json`.
Probing found `/-/files`, `/-/tree`, `/-/blob/...`, `/-/source`, `/-/browse`
and `/-/commits` all 404, so the `/-/` prefix that trails use does not apply
to repository files. There is **no anonymous raw endpoint** at that path:
`?raw=1` returns the same 90,594-byte shell, so the content arrives through
the application's own requests.

## 3. What this changes

1. **The repository is readable without an account.** Two independent
   anonymous clients, `curl` on the Mac and a never-signed-in Safari on
   another device, both received repository content, and the browser rendered
   a whole file. The 2026-11-26 version of this record stated that
   `et/unpolar/unpolar-architecture` is not public; that statement was an
   assumption and the measurement contradicts it. The host's own visibility
   setting was not read, so what is **[verified]** is the behaviour, not the
   setting.
2. **The link in ADR-0038 decision 5 can point at a file page.** For reading,
   the fallback it names, a page that needs no account, is not required.
3. **Trails still need an account.** The 307 on a trail page is unchanged, so
   the distinction is at the trail level, not the repository level. A link for
   people without accounts must therefore be a repository file link, never a
   trail link.
4. **The copy gesture is still unmeasured.** 33.14's pass rule says the text
   can be read **and copied**. Reading is shown. Copying needs a long press
   and a tap on "Copy" inside the web view, and the automation available here
   addresses only elements the runtime exposes; Safari exposes no element
   references for web content and offers no coordinate tap. This is a gap in
   the tooling, not evidence of a problem: the text is selectable DOM text.

## 4. Deviations from the method as written

1. **The device.** 33.14 names the floor iPhone and the floor Mac. The floor
   iPhone is locked (see
   [the not-run record](../2026-11-26-section-33-not-run/index.md)), and on
   the floor Mac Safari can be observed but not driven, because keystrokes
   need keyboard focus and the automation here is background-only by design.
   The simulator was used instead. 33.14's device column reads "Any, logged
   out", so this does not weaken the result, but it does mean no floor device
   has run it.
2. **The repository.** 33.14 asks for a purpose-made public test repository
   with one JSON file. None was created, because creating a repository is
   `entire repo`, which `entire agent-help` lists among the commands an agent
   should suggest and not run. This repository was used instead, which is
   adequate for reading and leaves the owner free to confirm with a
   purpose-made one.

**No value here is written into any budget or contract.**

## Evidence

[`evidence/repository-page-logged-out.png`](evidence/repository-page-logged-out.png)
and
[`evidence/json-file-page-logged-out.png`](evidence/json-file-page-logged-out.png).
