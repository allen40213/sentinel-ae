// Sentinel AE macOS helper (development preview; requires validation on macOS 14+).
// Never prompts for or bypasses TCC: Accessibility and Screen Recording must be
// granted by the user in System Settings to the signed helper/app identity.
import AppKit
import ApplicationServices
import CoreGraphics
import CryptoKit
import Foundation
import ScreenCaptureKit
import Vision

let protocolVersion = 1
let maxTicketLifetimeNs: Int64 = 5_000_000_000

// MARK: - IO

func send(_ obj: [String: Any]) {
    guard let data = try? JSONSerialization.data(withJSONObject: obj, options: []) else { return }
    FileHandle.standardOutput.write(data)
    FileHandle.standardOutput.write("\n".data(using: .utf8)!)
}

struct HelperError: Error, CustomStringConvertible {
    let description: String
    init(_ d: String) { description = d }
}

// MARK: - Roles

func normalizeRole(_ ax: String, _ subrole: String?, secure: Bool = false) -> String {
    if secure || subrole == "AXSecureTextField" { return "password" }
    switch ax {
    case "AXButton": return "button"
    case "AXTextField", "AXTextArea", "AXComboBox": return ax == "AXComboBox" ? "combobox" : "textbox"
    case "AXStaticText": return "label"
    case "AXCheckBox": return "checkbox"
    case "AXRadioButton": return "radio"
    case "AXWindow": return "window"
    case "AXSheet", "AXDialog": return "dialog"
    case "AXGroup", "AXSplitGroup", "AXScrollArea": return "group"
    case "AXLink": return "link"
    case "AXMenuItem": return "menuitem"
    case "AXTable", "AXOutline": return "table"
    case "AXList": return "list"
    case "AXApplication": return "application"
    case "AXWebArea": return "document"
    case "AXIncrementor": return "spinbutton"
    case "AXTabGroup": return "tablist"
    default: return ax.hasPrefix("AX") ? String(ax.dropFirst(2)).lowercased() : ax.lowercased()
    }
}

// Qt (6.11) reports QLineEdit password mode via the role description only, without the
// AXSecureTextField subrole, so both are checked; unknown text roles stay normal.
let secureRoleDescription = NSAccessibility.Role.textField.description(with: .secureTextField) ?? "secure text field"

func isSecureText(_ el: AXUIElement, _ axRole: String, _ sub: String?) -> Bool {
    if sub == "AXSecureTextField" { return true }
    guard ["AXTextField", "AXTextArea", "AXComboBox"].contains(axRole) else { return false }
    let rd = str(el, kAXRoleDescriptionAttribute) ?? ""
    return rd == secureRoleDescription || rd == "secure text field"
}

func attr(_ el: AXUIElement, _ name: String) -> AnyObject? {
    var v: AnyObject?
    return AXUIElementCopyAttributeValue(el, name as CFString, &v) == .success ? v : nil
}

func str(_ el: AXUIElement, _ name: String) -> String? { attr(el, name) as? String }

func frame(_ el: AXUIElement) -> CGRect? {
    guard let p = attr(el, kAXPositionAttribute), let s = attr(el, kAXSizeAttribute) else { return nil }
    var pt = CGPoint.zero, sz = CGSize.zero
    // AX positions are global, top-left origin, logical points (primary display origin).
    guard AXValueGetValue(p as! AXValue, .cgPoint, &pt), AXValueGetValue(s as! AXValue, .cgSize, &sz) else { return nil }
    return CGRect(origin: pt, size: sz)
}

func actionNames(_ el: AXUIElement) -> [String] {
    var names: CFArray?
    guard AXUIElementCopyActionNames(el, &names) == .success, let arr = names as? [String] else { return [] }
    return arr
}

// MARK: - State

final class Helper {
    var key: Data?
    var lease: (String, Int)?
    var used = Set<String>()
    var nodes: [String: AXUIElement] = [:]
    var sceneRevision = 0
    var windowServerReady = false

    func axTrusted() -> Bool {
        // No prompt: the user grants Accessibility in System Settings.
        let opts = [kAXTrustedCheckOptionPrompt.takeUnretainedValue() as String: false] as CFDictionary
        return AXIsProcessTrustedWithOptions(opts)
    }

    func capability(_ name: String, _ ok: Bool, _ okReason: String, _ noReason: String, denied: Bool = true) -> [String: Any] {
        ["name": name, "status": ok ? "supported" : (denied ? "denied" : "unavailable"),
         "reason": ok ? okReason : noReason, "validated_on_target": false]
    }

    func report() -> [String: Any] {
        let ax = axTrusted()
        let cap = CGPreflightScreenCaptureAccess()
        let caps: [[String: Any]] = [
            capability("structural_read", ax, "AXUIElement (Accessibility granted)", "Accessibility permission not granted in System Settings"),
            capability("semantic_action", ax, "AXPress / AXValue / AXFocused", "Accessibility permission not granted"),
            capability("screen_capture", cap, "ScreenCaptureKit (Screen Recording granted)", "Screen Recording permission not granted"),
            capability("pointer_input", false, "", "coordinate input not enabled in this preview; semantic AX actions only", denied: false),
            capability("keyboard_input", ax, "AX focus + CGEvent keys for allowlisted keys", "Accessibility permission not granted"),
            capability("focus_observation", ax, "kAXFocusedUIElementAttribute (polled)", "Accessibility permission not granted"),
            capability("user_input_observation", false, "", "passive global input monitoring is not used", denied: false),
            capability("overlay", false, "", "no overlay; the accessible task panel is the indicator", denied: false),
            capability("offline_speech", false, "", "provided by the Sentinel shell", denied: false),
        ]
        return ["backend": "macos-ax", "os_family": "macos", "session": "aqua", "is_fixture": false, "capabilities": caps]
    }

    func findApp(_ target: [String: Any]) -> NSRunningApplication? {
        // The stdin loop blocks the main run loop, so NSWorkspace's list is only refreshed when pumped.
        if let pid = target["pid"] as? Int { return NSRunningApplication(processIdentifier: pid_t(pid)) }
        RunLoop.current.run(until: Date())
        let apps = NSWorkspace.shared.runningApplications
        if let b = target["bundle_id"] as? String { return apps.first { $0.bundleIdentifier == b } }
        if let n = target["app_name"] as? String { return apps.first { $0.localizedName == n } }
        return nil
    }

    func observe(_ target: [String: Any], _ budget: [String: Any]) throws -> [String: Any] {
        guard axTrusted() else { throw HelperError("PermissionError: Accessibility permission not granted") }
        guard let app = findApp(target) else { throw HelperError("LookupError: target application not running") }
        let t0 = DispatchTime.now().uptimeNanoseconds
        let maxNodes = budget["max_nodes"] as? Int ?? 1500
        let maxDepth = budget["max_depth"] as? Int ?? 40
        let maxNs = UInt64((budget["max_ms"] as? Int ?? 2000)) * 1_000_000
        let root = AXUIElementCreateApplication(app.processIdentifier)
        AXUIElementSetMessagingTimeout(root, 0.5)
        sceneRevision += 1
        let epoch = sceneRevision
        nodes = [:]
        var out: [[String: Any]] = []
        var truncated = false
        var focusedId: String? = nil
        let focusedEl = attr(root, kAXFocusedUIElementAttribute)
        var stack: [(AXUIElement, Int, String?, String, [AXUIElement])] = [(root, 0, nil, "", [])]
        while let (el, depth, parent, container, ancestors) = stack.popLast() {
            if out.count >= maxNodes || DispatchTime.now().uptimeNanoseconds - t0 > maxNs { truncated = true; break }
            let axRole = str(el, kAXRoleAttribute) ?? "AXUnknown"
            let sub = str(el, kAXSubroleAttribute)
            let role = normalizeRole(axRole, sub, secure: isSecureText(el, axRole, sub))
            let protected = role == "password"
            var name = str(el, kAXTitleAttribute) ?? ""
            // A title borrowed from an enclosing group (Qt form rows use the group box as
            // AXTitleUIElement for unlabeled buttons) is not the control's own label.
            if !name.isEmpty, let tu = attr(el, kAXTitleUIElementAttribute), CFGetTypeID(tu) == AXUIElementGetTypeID() {
                let tel = tu as! AXUIElement
                if ancestors.contains(where: { CFEqual($0, tel) }), str(tel, kAXTitleAttribute) == name { name = "" }
            }
            if name.isEmpty { name = str(el, kAXDescriptionAttribute) ?? "" }
            if name.isEmpty, role == "label" { name = str(el, kAXValueAttribute) ?? "" }
            let nid = "m\(epoch)-\(out.count)"
            var states: [String] = []
            if let f = focusedEl, CFEqual(f, el) { states.append("focused"); focusedId = nid }
            if let en = attr(el, kAXEnabledAttribute) as? Bool, !en { states.append("disabled") }
            var actions = actionNames(el).map { $0 == "AXPress" ? "invoke" : $0.lowercased() }
            var settable: DarwinBoolean = false
            if !protected, AXUIElementIsAttributeSettable(el, kAXValueAttribute as CFString, &settable) == .success, settable.boolValue {
                actions.append("set_value")
            }
            var node: [String: Any] = [
                "node_id": nid, "role": role, "name": String(name.prefix(4000)), "source": "ax",
                "container_name": String(container.prefix(256)), "states": states,
                "actions": Array(Set(actions)).sorted().prefix(16).map { $0 },
                "sensitivity": protected ? "protected" : "normal",
                "source_ref": String("ax:\(epoch):\(out.count):\(axRole)".prefix(256)), "reading_index": out.count,
            ]
            if let p = parent { node["parent"] = p }
            if !protected, role == "textbox" || role == "combobox", let v = str(el, kAXValueAttribute) { node["value"] = String(v.prefix(4000)) }
            if let r = frame(el), r.width > 0, r.height > 0 {
                node["bounds"] = ["x": r.origin.x, "y": r.origin.y, "w": r.size.width, "h": r.size.height, "space": "global_desktop"]
            }
            out.append(node)
            nodes[nid] = el
            if depth >= maxDepth { truncated = true; continue }
            let nextContainer = (["group", "window", "dialog"].contains(role) && !name.isEmpty) ? name : container
            if let kids = attr(el, kAXChildrenAttribute) as? [AXUIElement] {
                let chain = ancestors + [el]
                for k in kids.prefix(500).reversed() { stack.append((k, depth + 1, nid, nextContainer, chain)) }
            }
        }
        let ageMs = Double(DispatchTime.now().uptimeNanoseconds - t0) / 1e6
        return [
            "os_family": "macos", "session": "aqua", "backend": "macos-ax", "pid": Int(app.processIdentifier),
            "app_identity": app.bundleIdentifier ?? (app.localizedName ?? "pid:\(app.processIdentifier)"),
            "window_id": "", "scene_revision": epoch, "transform_revision": 1, "transform_known": true,
            "permission": ["structural": "supported", "capture": CGPreflightScreenCaptureAccess() ? "supported" : "denied", "input": "supported"],
            "sources": ["ax"], "nodes": out, "focused_node": focusedId as Any, "truncated": truncated,
            "coverage_notes": [], "age_ms": ageMs,
        ]
    }

    func macInput(_ t: [String: Any]) -> String {
        let keys = ["ticket_id", "task_id", "step_id", "digest", "lease_token", "lease_epoch", "issued_ns", "expires_ns"]
        var parts = keys.map { k -> String in
            if let s = t[k] as? String { return s }
            if let n = t[k] as? NSNumber { return n.stringValue }
            return ""
        }
        parts.append((t["idempotent"] as? Bool ?? false) ? "1" : "0")
        return parts.joined(separator: "|")
    }

    func verifyTicket(_ t: [String: Any]) throws {
        guard let key = key else { throw HelperError("PermissionError: no session key") }
        let mac = HMAC<SHA256>.authenticationCode(for: Data(macInput(t).utf8), using: SymmetricKey(data: key))
        let hex = mac.map { String(format: "%02x", $0) }.joined()
        guard let given = t["mac"] as? String, hex.count == given.count,
              zip(hex.utf8, given.utf8).reduce(0, { $0 | ($1.0 ^ $1.1) }) == 0 else {
            throw HelperError("PermissionError: ticket MAC invalid")
        }
        guard let l = lease, l.0 == (t["lease_token"] as? String), l.1 == (t["lease_epoch"] as? NSNumber)?.intValue else {
            throw HelperError("PermissionError: lease revoked or not current in helper")
        }
        let issued = (t["issued_ns"] as? NSNumber)?.int64Value ?? 0
        let expires = (t["expires_ns"] as? NSNumber)?.int64Value ?? 0
        if expires - issued > maxTicketLifetimeNs { throw HelperError("PermissionError: ticket lifetime exceeds helper bound") }
        let tid = t["ticket_id"] as? String ?? ""
        if used.contains(tid) { throw HelperError("PermissionError: ticket already used") }
        used.insert(tid)
    }

    func dispatch(_ msg: [String: Any]) throws -> [String: Any] {
        guard let t = msg["ticket"] as? [String: Any] else { throw HelperError("ValueError: missing ticket") }
        try verifyTicket(t)
        guard (msg["scene_revision"] as? Int) == sceneRevision else { throw HelperError("PermissionError: node belongs to an older observation epoch") }
        guard let nid = msg["node_id"] as? String, let el = nodes[nid] else { throw HelperError("PermissionError: unknown node for this epoch") }
        let step = msg["step"] as? [String: Any] ?? [:]
        let kind = step["kind"] as? String ?? ""
        let params = step["params"] as? [String: String] ?? [:]
        var err: AXError = .success
        var detail = ""
        switch kind {
        case "set_value":
            guard let v = params["value"] else { throw HelperError("ValueError: value required") }
            err = AXUIElementSetAttributeValue(el, kAXValueAttribute as CFString, v as CFTypeRef); detail = "AXValue set"
        case "invoke":
            err = AXUIElementPerformAction(el, kAXPressAction as CFString); detail = "AXPress"
        case "focus":
            err = AXUIElementSetAttributeValue(el, kAXFocusedAttribute as CFString, kCFBooleanTrue); detail = "AXFocused"
        case "key":
            _ = AXUIElementSetAttributeValue(el, kAXFocusedAttribute as CFString, kCFBooleanTrue)
            try postKey(params["key"] ?? ""); detail = "CGEvent key \(params["key"] ?? "")"
        default:
            throw HelperError("PermissionError: \(kind) not allowlisted in macOS helper")
        }
        if err != .success { throw HelperError("PermissionError: AX error \(err.rawValue) (\(detail)); nothing applied") }
        return ["receipt": ["result": "dispatched", "effect": "known_ok", "detail": detail]]
    }

    func postKey(_ key: String) throws {
        let codes: [String: CGKeyCode] = ["Tab": 48, "Enter": 36, "Return": 36, "Space": 49, "Escape": 53,
                                          "Up": 126, "Down": 125, "Left": 123, "Right": 124, "Home": 115, "End": 119,
                                          "PageUp": 116, "PageDown": 121]
        var base = key
        var flags: CGEventFlags = []
        if key.hasPrefix("Shift+") { base = String(key.dropFirst(6)); flags.insert(.maskShift) }
        guard let code = codes[base] else { throw HelperError("PermissionError: key not allowlisted") }
        let down = CGEvent(keyboardEventSource: nil, virtualKey: code, keyDown: true)
        let up = CGEvent(keyboardEventSource: nil, virtualKey: code, keyDown: false)
        down?.flags = flags; up?.flags = flags
        down?.post(tap: .cghidEventTap); up?.post(tap: .cghidEventTap)
    }

    func releaseAllInput() {
        // Post key-up for modifiers Sentinel may hold; never synthesizes key-down.
        for code: CGKeyCode in [56, 60, 59, 62, 58, 61, 55, 54] {
            CGEvent(keyboardEventSource: nil, virtualKey: code, keyDown: false)?.post(tap: .cghidEventTap)
        }
    }

    func capture(_ target: [String: Any]) throws -> [String: Any] {
        guard CGPreflightScreenCaptureAccess() else { throw HelperError("PermissionError: Screen Recording permission not granted") }
        // ScreenCaptureKit asserts (CGS_REQUIRE_INIT) unless the window-server connection exists.
        if !windowServerReady {
            NSApplication.shared.setActivationPolicy(.prohibited)
            windowServerReady = true
        }
        let done = DispatchSemaphore(value: 0)
        var result: Result<[String: Any], Error> = .failure(HelperError("TimeoutError: capture timed out"))
        let pid = findApp(target)?.processIdentifier
        // Detached: top-level code runs on the main actor, which this synchronous call is blocking.
        Task.detached {
            do {
                let t0 = DispatchTime.now().uptimeNanoseconds
                let content = try await SCShareableContent.excludingDesktopWindows(true, onScreenWindowsOnly: true)
                guard let win = content.windows.first(where: { pid != nil && $0.owningApplication?.processID == pid }) else {
                    throw HelperError("LookupError: no on-screen window for target")
                }
                let filter = SCContentFilter(desktopIndependentWindow: win)
                let cfg = SCStreamConfiguration()
                let scale = CGFloat(filter.pointPixelScale)
                cfg.width = Int(win.frame.width * scale); cfg.height = Int(win.frame.height * scale)
                let img = try await SCScreenshotManager.captureImage(contentFilter: filter, configuration: cfg)
                let rep = NSBitmapImageRep(cgImage: img)
                guard let png = rep.representation(using: .png, properties: [:]) else { throw HelperError("png encode failed") }
                result = .success(["png_b64": png.base64EncodedString(), "width": img.width, "height": img.height,
                                   "scale": Double(scale), "origin": [win.frame.origin.x, win.frame.origin.y],
                                   "age_ms": Double(DispatchTime.now().uptimeNanoseconds - t0) / 1e6])
            } catch { result = .failure(error) }
            done.signal()
        }
        // Pump the main run loop while waiting; ScreenCaptureKit may deliver work to the main queue.
        let deadline = Date().addingTimeInterval(4)
        while done.wait(timeout: .now()) == .timedOut, Date() < deadline {
            RunLoop.current.run(mode: .default, before: Date().addingTimeInterval(0.02))
        }
        return try result.get()
    }

    func ocr(_ msg: [String: Any]) throws -> [String: Any] {
        guard let b64 = msg["png_b64"] as? String, let data = Data(base64Encoded: b64),
              let src = CGImageSourceCreateWithData(data as CFData, nil),
              let img = CGImageSourceCreateImageAtIndex(src, 0, nil) else { throw HelperError("ValueError: png_b64 required") }
        let req = VNRecognizeTextRequest()
        req.recognitionLevel = .accurate
        try VNImageRequestHandler(cgImage: img, options: [:]).perform([req])
        let lines: [[String: Any]] = (req.results ?? []).compactMap { obs in
            guard let c = obs.topCandidates(1).first else { return nil }
            let b = obs.boundingBox  // normalized, bottom-left origin; client converts (transforms.vision_to_screenshot)
            return ["text": c.string, "confidence": c.confidence, "x": b.origin.x, "y": b.origin.y, "w": b.width, "h": b.height]
        }
        return ["lines": lines, "width": img.width, "height": img.height, "space": "vision_normalized"]
    }

    func handle(_ msg: [String: Any]) throws -> [String: Any] {
        let op = msg["op"] as? String ?? ""
        if op == "hello" {
            guard (msg["protocol"] as? Int) == protocolVersion, let hex = msg["key"] as? String else { throw HelperError("ValueError: protocol mismatch") }
            var d = Data(); var i = hex.startIndex
            while i < hex.endIndex { let j = hex.index(i, offsetBy: 2); d.append(UInt8(hex[i..<j], radix: 16) ?? 0); i = j }
            key = d
            return ["helper": "macos-ax", "version": protocolVersion, "os": "macos", "session": "aqua"]
        }
        guard key != nil else { throw HelperError("PermissionError: hello required") }
        switch op {
        case "capabilities": return ["report": report()]
        case "observe": return ["observation": try observe(msg["target"] as? [String: Any] ?? [:], msg["budget"] as? [String: Any] ?? [:])]
        case "lease":
            guard let tok = msg["token"] as? String, let ep = msg["epoch"] as? Int else { throw HelperError("ValueError: lease") }
            lease = (tok, ep); return [:]
        case "revoke": lease = nil; return [:]
        case "release_all_input": releaseAllInput(); return [:]
        case "dispatch": return try dispatch(msg)
        case "capture": return try capture(msg["target"] as? [String: Any] ?? [:])
        case "ocr": return try ocr(msg)
        case "shutdown": return ["bye": true]
        default: throw HelperError("ValueError: unknown op \(op)")
        }
    }
}

let helper = Helper()
while let line = readLine(strippingNewline: true) {
    guard let data = line.data(using: .utf8),
          let msg = (try? JSONSerialization.jsonObject(with: data)) as? [String: Any] else { continue }
    let rid = msg["id"] ?? NSNull()
    do {
        var body = try helper.handle(msg)
        body["id"] = rid; body["ok"] = true
        send(body)
    } catch {
        send(["id": rid, "ok": false, "error": String(describing: error).prefix(500).description])
    }
    if (msg["op"] as? String) == "shutdown" { break }
}
