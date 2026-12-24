---
id: "060"
trail: H
repository: github.com/bajor/unpolar
depends_on: ["076", "050b"]
status: Planned
---
# 060. Complete accessibility and compatibility verification

**[design choice]** Verify usable behavior across the declared platform matrix.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Compatibility matrix](../../22-apple-verification.md#224-compatibility-matrix-and-performance-decisions)
- [Site resilience](../../06-plugin-architecture.md#compatibility-and-resilience)
- [Presentation and reveal](../../07-module-catalog-contracts.md#important-boundaries)

## Deliver

1. Run the declared R1 platform matrix ([ADR-0065](../../adr/0065-single-mobile-floor-device.md)):
   physical `@device` runs on current OS for `floor-mobile` (`iPad Air M3`,
   portrait and landscape) and `floor-mac` (`MacBook Air M4`), plus simulator
   runs for minimum supported OS (`26.0`) and iPhone compact-screen layouts.
2. Verify VoiceOver, keyboard operation, text scaling, overlay/Reveal button
   contrast across X (`Light`, `Dim #15202b`, `Lights Out #000000`) and
   Instagram page themes independent of OS `prefers-color-scheme`, English and
   Polish locales and Polish/Unicode content handling across agreement,
   onboarding/Safari setup, popup, site/decision settings, local reset, and the
   R1 inference scope: a dimmed item, its covering filter and question name and
   its reveal action, the filter editor (including character/post-token counters
   and threshold/limit help buttons) and "Try it" on typed text. (Model
   import/rollback and imported-site screens wait for R2; no release has a
   collection screen, ADR-0081.)
3. Include permission denial/recovery, long content, error status and destructive
   confirmation, repairing the owning implementation rather than adding UI exceptions.

## Verification and evidence

Record observable navigation/action/result assertions and required human assistive
checks. Reuse earlier journeys where they already prove the case; add only missing
coverage. Screenshots support evidence but do not replace behavioral assertions.

## Stop conditions

Do not infer physical behavior from a simulator, introduce undeclared localization
requirements, or test incidental styling constants instead of user capability.

## Acceptance

Every required matrix row and accessible core action has actual evidence, including
denial/recovery paths, with missing rows explicitly blocking the applicable tier.
