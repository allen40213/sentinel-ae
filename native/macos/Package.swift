// swift-tools-version:5.9
// Sentinel AE macOS helper: AXUIElement structure/actions, ScreenCaptureKit capture,
// Vision OCR. Speaks the stdio JSON-lines helper protocol (docs/adr/0003).
import PackageDescription

let package = Package(
    name: "sentinel-macos-helper",
    platforms: [.macOS(.v14)],
    targets: [
        .executableTarget(
            name: "sentinel-macos-helper",
            path: "Sources/SentinelMacHelper",
            linkerSettings: [
                .linkedFramework("ApplicationServices"),
                .linkedFramework("AppKit"),
                .linkedFramework("ScreenCaptureKit"),
                .linkedFramework("Vision"),
                .linkedFramework("CryptoKit"),
            ]
        ),
    ]
)
