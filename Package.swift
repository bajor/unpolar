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
        )
    ],
    dependencies: [
        .package(
            url: "https://github.com/x-sheep/swift-property-based.git",
            exact: "2.1.0"
        )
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
    ]
)
