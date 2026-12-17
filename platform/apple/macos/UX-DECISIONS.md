# UX Decisions: platform-apple-macos

Records every justified custom UI control replacement in the macOS app (`platform/apple/macos/App/`, `platform/apple/shared/UI/`) and Safari Web Extension UI (`platform/apple/macos/Extension/Resources/`).

## Rule (Task P10 — Native First)

Use native Apple SwiftUI, AppKit, and standard Safari Web Extension HTML controls wherever they meet R1 inference needs. Any custom replacement must have a complete entry below with all six required fields before `macos-app-ux` will pass:

```markdown
### <ControlName>

- **Screen:** `<ScreenViewName>`
- **Element:** `<accessibilityIdentifier or element name>`
- **Need:** <R1 inference need served>
- **Native option tried:** <Native Apple API or component evaluated>
- **Concrete shortfall:** <Concrete reason native option could not meet the need>
- **Evidence:** <Test, measurement, or SDK/HIG reference demonstrating the shortfall>
```

## Justified Custom Replacements

_None yet — the current R1 macOS shell (`UnpolarMacOSApp` / `UnpolarInertStatusView`) and inert Safari Web Extension use only native Apple components._
