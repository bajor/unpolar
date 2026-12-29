---
type: ADR
status: Accepted
amends: "ADR-0040, ADR-0043, ADR-0055, ADR-0056 and ADR-0058 (deferred sync scope and free import timing)"
amended_by: "0063 (the collection choice and retention policy stay on each device; CloudKit carries only collected data) and 0071 (R2 opens model import to any compliant non-basal model and moves opt-in collection, private capture sync and self-export to R2 Free), 0075 (R2 ships after R1 and before the mid-2027 milestone), 0081 (no capture sync; model import stays)"
---
# ADR-0059: R2 reserves CloudKit for Premium collection and opens model import to everyone

**Amended on 2026-12-09 by [ADR-0063](0063-icloud-syncs-only-collected-data.md):** the collection choice no longer follows a separate sync rule; it and the retention policy stay on each device, and CloudKit carries only captures, feedback events and their removal tombstones. The text below is kept as decided then.

## Decision

**[user requirement, 2026-12-07]** R2 offers compatible model import to
everyone after the mid-2027 milestone. Section 8.5 defines the checks. The user
may use an independently obtained artifact on either platform, without
payment, a product account or permission from the project. This grants no
access to unpolar's collection or fine-tuning features.

**[user requirement, 2026-12-07]** CloudKit sync is part of Premium collection
in R2 when that capability ships. Its records belong to the capture path
under the access and consent checks of [ADR-0058](0058-premium-collection-and-training.md).
The collection choice follows its existing separate sync rule. Site
switches, imported site documents, filters, decision settings and active
model choices stay on the device. Opening a model file explicitly selected
from iCloud Drive uses the system file picker and creates no unpolar
CloudKit subscription.

## Consequences and verification

- Section 9 owns sync record scope. Removing configuration sync also removes
  the CloudKit configuration history and restore. The user configures each
  device independently. Cards 084 and 085 are withdrawn.
- MODEL-03, MODEL-08 and the 077 import journey check compatible, rejected
  and failed-activation paths. An incompatible iOS candidate never replaces
  the current iOS tuple. A Mac-only import leaves iOS available with its
  current model.
- CFG-01 exercises the Premium record allowlist and account partition. REL-01
  and SEC-01 check the free closure and local journeys for absence of an
  unpolar CloudKit path.

See the [requirements](../02-product-business-architecture.md#stable-requirement-references),
[gate catalog](../20-enforcement.md#203-gate-catalog) and
[release allocation](../25-roadmap.md#254-releases-after-bootstrap).
