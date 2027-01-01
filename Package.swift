// swift-tools-version: 6.2

import PackageDescription

let strictSwiftSettings: [SwiftSetting] = [
    .swiftLanguageMode(.v6),
    .treatAllWarnings(as: .error),
]

let package = Package(
    name: "Unpolar",
    platforms: [
        .iOS(.v26),
        .macOS(.v26),
    ],
    products: [
        .library(
            name: "SharedContracts",
            targets: ["SharedContracts"]
        ),
        .library(
            name: "Tokens",
            targets: ["Tokens"]
        ),
        .library(
            name: "ConsentComposition",
            targets: ["ConsentComposition"]
        ),
        .library(
            name: "FilterSettingsComposition",
            targets: ["FilterSettingsComposition"]
        ),
        .library(
            name: "ModelManagementComposition",
            targets: ["ModelManagementComposition"]
        ),
    ],
    dependencies: [
        .package(
            url: "https://github.com/x-sheep/swift-property-based.git",
            exact: "2.1.0"
        ),
        .package(
            url: "https://github.com/bajor/unpolar-inference.git",
            exact: "7.1.0"
        ),
    ],
    targets: [
        .target(
            name: "SharedContracts",
            path: "shared/contracts/swift/Sources",
            swiftSettings: strictSwiftSettings
        ),
        .testTarget(
            name: "SharedContractsTests",
            dependencies: [
                "SharedContracts",
                .product(name: "PropertyBased", package: "swift-property-based"),
            ],
            path: "shared/contracts/swift/Tests",
            swiftSettings: strictSwiftSettings
        ),
        .target(
            name: "Tokens",
            path: "shared/tokens/swift/Sources",
            swiftSettings: strictSwiftSettings
        ),
        .testTarget(
            name: "TokensTests",
            dependencies: [
                "Tokens"
            ],
            path: "shared/tokens/swift/Tests",
            swiftSettings: strictSwiftSettings
        ),
        .target(
            name: "ConsentDomain",
            dependencies: ["SharedContracts"],
            path: "features/consent/swift/Domain",
            swiftSettings: strictSwiftSettings
        ),
        .target(
            name: "ConsentAdapters",
            dependencies: ["ConsentDomain", "SharedContracts"],
            path: "features/consent/swift/Adapters",
            swiftSettings: strictSwiftSettings
        ),
        .target(
            name: "ConsentComposition",
            dependencies: ["ConsentDomain", "ConsentAdapters", "SharedContracts"],
            path: "features/consent/swift/Composition",
            swiftSettings: strictSwiftSettings
        ),
        .testTarget(
            name: "ConsentTests",
            dependencies: [
                "ConsentDomain",
                "ConsentAdapters",
                "ConsentComposition",
                "SharedContracts",
                .product(name: "PropertyBased", package: "swift-property-based"),
            ],
            path: "features/consent/swift/Tests",
            swiftSettings: strictSwiftSettings
        ),
        .target(
            name: "FilterSettingsDomain",
            dependencies: ["SharedContracts"],
            path: "features/filter-settings/swift/Domain",
            swiftSettings: strictSwiftSettings
        ),
        .target(
            name: "FilterSettingsAdapters",
            dependencies: ["FilterSettingsDomain", "SharedContracts"],
            path: "features/filter-settings/swift/Adapters",
            swiftSettings: strictSwiftSettings
        ),
        .target(
            name: "FilterSettingsComposition",
            dependencies: ["FilterSettingsDomain", "FilterSettingsAdapters", "SharedContracts"],
            path: "features/filter-settings/swift/Composition",
            swiftSettings: strictSwiftSettings
        ),
        .testTarget(
            name: "FilterSettingsTests",
            dependencies: [
                "FilterSettingsDomain",
                "FilterSettingsAdapters",
                "FilterSettingsComposition",
                "SharedContracts",
                .product(name: "PropertyBased", package: "swift-property-based"),
            ],
            path: "features/filter-settings/swift/Tests",
            swiftSettings: strictSwiftSettings
        ),
        .target(
            name: "ModelManagementDomain",
            dependencies: [
                "SharedContracts",
                .product(name: "DecisionContract", package: "unpolar-inference"),
                .product(name: "ModelAdmission", package: "unpolar-inference"),
            ],
            path: "features/model-management/swift/Domain",
            swiftSettings: strictSwiftSettings
        ),
        .target(
            name: "ModelManagementAdapters",
            dependencies: [
                "ModelManagementDomain",
                "SharedContracts",
                .product(name: "DecisionKit", package: "unpolar-inference"),
            ],
            path: "features/model-management/swift/Adapters",
            swiftSettings: strictSwiftSettings
        ),
        .target(
            name: "ModelManagementComposition",
            dependencies: [
                "ModelManagementDomain",
                "ModelManagementAdapters",
                "SharedContracts",
                .product(name: "DecisionKit", package: "unpolar-inference"),
            ],
            path: "features/model-management/swift/Composition",
            swiftSettings: strictSwiftSettings
        ),
        .testTarget(
            name: "ModelManagementTests",
            dependencies: [
                "ModelManagementDomain",
                "ModelManagementAdapters",
                "ModelManagementComposition",
                "SharedContracts",
                .product(name: "DecisionKit", package: "unpolar-inference"),
                .product(name: "PropertyBased", package: "swift-property-based"),
            ],
            path: "features/model-management/swift/Tests",
            swiftSettings: strictSwiftSettings
        ),
    ]
)
