---
id: "065"
trail: H
repository: github.com/bajor/unpolar
depends_on: ["064"]
owner_gate: true
status: Planned
---
# 065. Perform the explicitly authorized R1 TestFlight beta release and publish website invitations

**[design choice]** External beta publication and public invitation activation
are separate human-authorized operations, and R1 concludes with a TestFlight
external beta release rather than App Store submission
([ADR-0069](../../adr/0069-r1-testflight-beta-and-website-invitations.md)).

## Read first

- [Agent protocol](../agent-protocol.md)
- [Release candidate acceptance](064-exact-candidate-review.md)
- [One-payload release](../../24-github-actions-automation.md#241-workflows)
- [Apple release constraints](../../22-apple-verification.md#225-release-evidence-and-acceptance)

## Deliver

1. Verify explicit owner release authorization, required maintainer blocks,
   `platform/apple/shared/legal/r1-free-release-assessment.yaml` (`LEGAL-01`),
   exact candidate evidence from task `064`, and the authorized App Store Connect
   / TestFlight signing and external beta access (EU DSA storefront declaration
   remains deferred until later post-R1 App Store submission per
   [ADR-0069](../../adr/0069-r1-testflight-beta-and-website-invitations.md)).
   The backlog itself grants none of these permissions.
2. Publish only the verified payload through task P17's delivery pipeline and its
   `approve` maintainer block to the **TestFlight external testing group**
   (`make release-beta-publish TARGET="$${UNPOLAR_TARGET}" CHANNEL=testflight TESTFLIGHT_GROUP=external PAYLOAD=build/release`),
   clear Apple **Beta App Review**, and enable the owner-controlled public
   TestFlight invitation link (`https://testflight.apple.com/join/...`) with the
   owner's chosen tester limit; do not alter the binary, signing route,
   metadata or privacy claims silently, and **do not submit R1 to the public
   App Store** (`ADR-0069`).
3. Publish the verified final sealed release manifest, beta release notes, and
   the **active static TestFlight testing invitation links** (in English on `/`
   + `/beta/` and in Polish on `/pl/` + `/pl/beta/`, using plain hyperlinks with
   zero `<form>`, `<script>`, or email collection, passing `WEB-01` and
   `verify-website-sync`) to `github.com/bajor/unpolar-website`
   (<https://bajor.github.io/unpolar-website/>). Record release identity, actual Apple
   Beta App Review and TestFlight invitation state, active invitation URLs,
   supported configuration and follow-up ownership. Provide the user the real
   outcome and URLs.

## Verification and evidence

Match published identifiers/digests to task 064, confirm the authorized
TestFlight external beta and Beta App Review state using the authoritative App
Store Connect / TestFlight workflow, verify the live website invitation links on
`https://bajor.github.io/unpolar-website/` (`/beta/` and `/pl/beta/`), and verify the
released TestFlight install on `floor-mobile` + `floor-mac` when available. Keep
private credentials and review access details outside public records.

## Stop conditions

Upload started, queued Beta App Review, pending approval, or an unenabled
TestFlight invitation link is not completed publication. Rejection, requested
changes or a changed payload returns to verification. Never bypass a gate,
change credentials, submit to the public App Store in R1, or infer approval
from the preceding task.

## Acceptance

Accept this task (and R1 completion) only after authorized TestFlight external
beta publication, live website invitation publishing, and released-install
verification of the verified payload. A pending, rejected or blocked outcome
must be reported with its next owner action, but is not completion of this task
or of R1.
