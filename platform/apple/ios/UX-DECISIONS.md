# UX Decisions: platform-apple-ios

Records every justified custom UI control replacement in the iOS/iPadOS app (`platform/apple/ios/App/`, `platform/apple/shared/UI/`) and Safari Web Extension UI (`platform/apple/ios/Extension/Resources/`).

## Rule (Task P10 — Native First)

Use native Apple SwiftUI, UIKit, and standard Safari Web Extension HTML controls wherever they meet R1 inference needs. Any custom replacement must have a complete entry below with all six required fields before `ios-app-ux` will pass:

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

_None yet — the current R1 iOS/iPadOS shell (`UnpolarIOSApp` / `UnpolarInertStatusView`) and inert Safari Web Extension use only native Apple components._
