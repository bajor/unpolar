# Bundled Platform Default Models (`071a`, `MODEL-02`)

Verifies that each Apple archive embeds strictly one digest-verified read-only
platform default model inside `UnpolarBundledModel.framework` (`Embed & Sign`
on `.app` only; `Do Not Embed` on `.appex` and macOS `.xpc`) without copying
weights into the App Group container.

## Commands

```sh
# 1. Fetch, SHA-256 verify, LIC-01 check, and stage platform defaults into build/bundled-models/
make fetch-models

# 2. Build and run host/simulator suites (`UnpolarIOSSkeletonTests`, `UnpolarMacOSSkeletonTests`)
make apple-test

# 3. Audit built iOS and macOS archives against MODEL-02 caps (572 MiB / 858 MiB) and ITMS-90206
make model-size-built
```

## Physical Device Cross-Process `mmap` Check (`B3`, `@device`)

On physical `floor-mobile` (`iPhone Air` first, `iPad Air M3` fallback per `ADR-0099`) and `floor-mac`, run
`UnpolarIOSBundledModelTests/testB3ContainingAppAndExtensionMmapSameReadOnlyBundledModelOnIPadOS`
and
`UnpolarMacOSBundledModelTests/testB3ContainingAppAndExtensionMmapSameReadOnlyBundledModelOnMacOS`
to confirm `.app` and sandboxed `SafariWebExtensionHandler` open and `mmap` the
exact same `(st_dev, st_ino)` GGUF file (`magicHeaderASCII == "GGUF"`) with
zero `.gguf` bytes copied into the raw App Group container.
