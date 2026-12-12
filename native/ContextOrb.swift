import AppKit
import SwiftUI
import ApplicationServices

func emit(_ value: [String: Any]) {
    if let data = try? JSONSerialization.data(withJSONObject: value), let line = String(data: data, encoding: .utf8) {
        print(line); fflush(stdout)
    }
}

final class OrbState: ObservableObject {
    @Published var mode = "Listening"
    @Published var muted = false
}

struct FogOrb: View {
    @ObservedObject var state: OrbState
    @Environment(\.accessibilityReduceMotion) var reduceMotion
    @State private var drifting = false
    var body: some View {
        VStack(spacing: 4) {
            ZStack {
                Circle().fill(RadialGradient(colors: [.white.opacity(0.42), .indigo.opacity(0.24), .clear], center: .center, startRadius: 0, endRadius: 66)).blur(radius: 12)
                Ellipse().fill(AngularGradient(colors: [.clear, .white.opacity(0.8), .indigo.opacity(0.5), .clear], center: .center))
                    .frame(width: 78, height: 94).blur(radius: 14)
                    .rotationEffect(.degrees(drifting ? 290 : 0))
                    .scaleEffect(drifting ? 1.12 : 0.88)
                Circle().fill(.white.opacity(0.7)).frame(width: 38, height: 38).blur(radius: 17)
            }
            .frame(width: 138, height: 122)
            .scaleEffect(state.mode == "Speaking" ? 1.10 : 1.0)
            .animation(.easeInOut(duration: 0.45), value: state.mode)
            .opacity(state.muted ? 0.45 : 1)
            .accessibilityHidden(true)
            .onAppear { if !reduceMotion { withAnimation(.easeInOut(duration: 5).repeatForever(autoreverses: true)) { drifting = true } } }
            Text("Sentinel · \(state.mode)").font(.system(size: 13, weight: .medium)).foregroundStyle(.white)
                .padding(.horizontal,10).padding(.vertical,5).background(.black.opacity(0.72),in:Capsule())
                .accessibilityLabel("Sentinel. \(state.mode)")
            HStack(spacing: 12) {
                Button { emit(["event":"mute_call"]) } label: { Image(systemName: state.muted ? "mic.slash.fill" : "mic.fill").frame(width: 38, height: 38) }.accessibilityLabel(state.muted ? "Unmute microphone" : "Mute microphone")
                Button { emit(["event":"stop_tasks"]) } label: { Image(systemName: "stop.fill").frame(width: 38, height: 38) }.accessibilityLabel("Stop computer tasks")
                Button { emit(["event":"end_call"]) } label: { Image(systemName: "phone.down.fill").frame(width: 38, height: 38).foregroundStyle(.white).background(Color(red: 0.6, green: 0.13, blue: 0.24), in: Circle()) }.accessibilityLabel("End voice call")
            }.buttonStyle(.plain).foregroundStyle(.white).padding(5).background(.black.opacity(0.72),in:Capsule())
        }
        .padding(.horizontal, 20).padding(.bottom, 12)
    }
}

final class Companion {
    let state = OrbState()
    var panel: NSPanel?
    var history: [NSRunningApplication] = []
    var bound: NSRunningApplication?
    var activationTimer: Timer?
    let blocked = Set(["com.apple.Passwords", "com.apple.keychainaccess", "com.apple.systempreferences", "com.apple.loginwindow"])
    init() {
        if let current = NSWorkspace.shared.frontmostApplication { history = [current] }
        NSWorkspace.shared.notificationCenter.addObserver(forName: NSWorkspace.didActivateApplicationNotification, object: nil, queue: .main) { [weak self] note in
            guard let app = note.userInfo?[NSWorkspace.applicationUserInfoKey] as? NSRunningApplication, app.processIdentifier != ProcessInfo.processInfo.processIdentifier else { return }
            self?.history.removeAll { $0.processIdentifier == app.processIdentifier || $0.isTerminated }
            self?.history.insert(app, at: 0)
            if (self?.history.count ?? 0) > 12 { self?.history.removeLast() }
        }
        activationTimer = Timer.scheduledTimer(withTimeInterval: 0.3, repeats: true) { [weak self] _ in
            guard let self, let app = NSWorkspace.shared.frontmostApplication, app.processIdentifier != ProcessInfo.processInfo.processIdentifier else { return }
            if self.history.first?.processIdentifier != app.processIdentifier {
                self.history.removeAll { $0.processIdentifier == app.processIdentifier || $0.isTerminated }
                self.history.insert(app, at: 0)
                if self.history.count > 12 { self.history.removeLast() }
            }
        }
    }
    func show() {
        if panel == nil {
            let frame = NSScreen.main?.visibleFrame ?? NSRect(x: 0, y: 0, width: 1000, height: 800)
            let window = NSPanel(contentRect: NSRect(x: frame.maxX - 252, y: frame.minY + 26, width: 226, height: 215), styleMask: [.borderless, .nonactivatingPanel], backing: .buffered, defer: false)
            window.level = .floating; window.isOpaque = false; window.backgroundColor = .clear
            window.title = "Sentinel voice controls"
            window.hasShadow = false; window.isMovableByWindowBackground = true
            window.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary]
            window.contentView = NSHostingView(rootView: FogOrb(state: state))
            panel = window
        }
        panel?.orderFrontRegardless()
    }
    func restore(reply: @escaping ([String: Any]) -> Void) {
        show()
        let current = NSWorkspace.shared.frontmostApplication?.processIdentifier
        guard let previous = history.first(where: { $0.processIdentifier != current && !$0.isTerminated && !blocked.contains($0.bundleIdentifier ?? "") }) else {
            reply(["restored":false,"message":"Call connected. No earlier application was observed; keep your work window open."]); return
        }
        bound = previous
        var targetWindow: AXUIElement?
        if AXIsProcessTrusted(), let raw = attribute(AXUIElementCreateApplication(previous.processIdentifier), kAXFocusedWindowAttribute), CFGetTypeID(raw) == AXUIElementGetTypeID() { targetWindow = unsafeBitCast(raw,to:AXUIElement.self) }
        _ = previous.activate(options: [])
        if let window = targetWindow { _ = AXUIElementPerformAction(window,kAXRaiseAction as CFString) }
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.35) {
            let restored = NSWorkspace.shared.frontmostApplication?.processIdentifier == previous.processIdentifier
            var exact = false
            if restored, let target = targetWindow, let focused = self.attribute(AXUIElementCreateSystemWide(),kAXFocusedWindowAttribute) { exact = CFEqual(focused,target) }
            reply(["restored":restored,"windowVerified":exact,"app":previous.localizedName ?? "Application","message":restored ? "Returned to \(previous.localizedName ?? "your previous application").\(exact ? " Work window verified." : " Exact window not verified.")" : "Call connected; the previous application could not be activated.","accessibilityAvailable":AXIsProcessTrusted()])
        }
    }
    func attribute(_ element: AXUIElement, _ name: String) -> CFTypeRef? {
        var value: CFTypeRef?; guard AXUIElementCopyAttributeValue(element, name as CFString, &value) == .success else { return nil }; return value
    }
    func context() -> [String: Any] {
        guard let app = bound, !app.isTerminated, !blocked.contains(app.bundleIdentifier ?? "") else { return ["available":false,"reason":"No work application is bound to this call."] }
        var result: [String: Any] = ["app":app.localizedName ?? "Application","bundleId":app.bundleIdentifier ?? "","source":"macOS Accessibility","capturedAt":ISO8601DateFormatter().string(from:Date()),"scope":"Read-only context from the application restored for this call. Computer actions operate in Sentinel's separate Linux desktop."]
        guard AXIsProcessTrusted() else { result["available"] = false; result["reason"] = "The local companion needs Accessibility permission to inspect this application. Application identity alone does not establish screen context."; return result }
        let application = AXUIElementCreateApplication(app.processIdentifier)
        guard let raw = attribute(application, kAXFocusedWindowAttribute), CFGetTypeID(raw) == AXUIElementGetTypeID() else { result["available"] = false; result["reason"] = "No accessible window was exposed."; return result }
        let window = unsafeBitCast(raw, to: AXUIElement.self)
        let title = attribute(window, kAXTitleAttribute) as? String ?? ""
        if title.range(of: "api.?key|password|credential|secret", options: [.regularExpression,.caseInsensitive]) != nil { result["available"] = false; result["reason"] = "Sensitive window excluded from context."; return result }
        result["window"] = title
        var nodes: [[String: Any]] = []
        func visit(_ element: AXUIElement, depth: Int, path: String) {
            if depth > 7 || nodes.count >= 120 { return }
            let role = attribute(element, kAXRoleAttribute) as? String ?? "unknown"
            if attribute(element,kAXSubroleAttribute) as? String == "AXSecureTextField" { return }
            let label = attribute(element, kAXTitleAttribute) as? String ?? attribute(element, kAXDescriptionAttribute) as? String ?? ""
            var node: [String: Any] = ["ref":path,"role":role,"name":String(label.prefix(200)),"focused":attribute(element,kAXFocusedAttribute) as? Bool ?? false]
            if let rawPosition = attribute(element,kAXPositionAttribute), CFGetTypeID(rawPosition) == AXValueGetTypeID() {
                var point = CGPoint.zero; if AXValueGetValue(unsafeBitCast(rawPosition,to:AXValue.self), .cgPoint, &point) { node["x"] = point.x; node["y"] = point.y }
            }
            nodes.append(node)
            if let children = attribute(element,kAXChildrenAttribute) as? [AXUIElement] { for (index,child) in children.prefix(40).enumerated() { visit(child,depth:depth+1,path:path+".\(index)") } }
        }
        visit(window,depth:0,path:"window")
        result["available"] = true; result["nodes"] = nodes; result["coverage"] = "Bounded accessibility tree; may omit remote application contents."
        return result
    }
    func command(_ request: [String: Any]) {
        let id = request["id"] as? String ?? ""
        switch request["command"] as? String {
        case "choose_vault":
            let chooser = NSOpenPanel()
            chooser.title = "Choose your Obsidian vault"
            chooser.message = "Select the vault folder. Sentinel will not read it until you confirm the folders to connect."
            chooser.canChooseDirectories = true; chooser.canChooseFiles = false; chooser.allowsMultipleSelection = false
            NSApp.activate(ignoringOtherApps: true)
            chooser.begin { response in
                emit(["id":id,"selected":response == .OK,"path":response == .OK ? (chooser.url?.path ?? "") : ""])
            }
        case "status": emit(["id":id,"ready":true,"accessibilityAvailable":AXIsProcessTrusted(),"boundApp":bound?.localizedName ?? "","observedApplications":history.count])
        case "bind":
            if let app = NSWorkspace.shared.frontmostApplication, !blocked.contains(app.bundleIdentifier ?? ""), app.processIdentifier != ProcessInfo.processInfo.processIdentifier {
                bound = app; emit(["id":id,"bound":true,"message":"Work context set to \(app.localizedName ?? "the current application").","accessibilityAvailable":AXIsProcessTrusted()])
            } else { emit(["id":id,"bound":false,"message":"This application is excluded from context."]) }
        case "restore": restore { result in var response = result; response["id"] = id; emit(response) }
        case "context": var result = context(); result["id"] = id; emit(result)
        case "orb": state.mode = request["mode"] as? String ?? "Listening"; state.muted = request["muted"] as? Bool ?? false; show(); emit(["id":id,"ok":true])
        case "hide": panel?.orderOut(nil); bound = nil; emit(["id":id,"ok":true])
        default: emit(["id":id,"error":"Unknown companion command."])
        }
    }
}

let application = NSApplication.shared
application.setActivationPolicy(.accessory)
let companion = Companion()
emit(["event":"ready"])
DispatchQueue.global(qos: .userInitiated).async {
    while let line = readLine() {
        guard let data = line.data(using:.utf8), let request = try? JSONSerialization.jsonObject(with:data) as? [String:Any] else { continue }
        DispatchQueue.main.async { companion.command(request) }
    }
    DispatchQueue.main.async { application.terminate(nil) }
}
application.run()
