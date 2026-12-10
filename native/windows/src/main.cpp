// Sentinel AE Windows helper (development preview; requires validation on Windows 10/11).
// Runs at the user's integrity level. Never elevates, never targets secure desktops or
// higher-integrity windows (UIPI applies), never injects into other processes.
#include <windows.h>
#include <bcrypt.h>
#include <d3d11.h>
#include <dxgi1_2.h>
#include <UIAutomation.h>
#include <windows.graphics.capture.interop.h>
#include <windows.graphics.directx.direct3d11.interop.h>
#include <winrt/Windows.Foundation.h>
#include <winrt/Windows.Foundation.Collections.h>
#include <winrt/Windows.Globalization.h>
#include <winrt/Windows.Graphics.Capture.h>
#include <winrt/Windows.Graphics.DirectX.Direct3D11.h>
#include <winrt/Windows.Graphics.Imaging.h>
#include <winrt/Windows.Media.Ocr.h>
#include <winrt/Windows.Security.Cryptography.h>
#include <winrt/Windows.Storage.Streams.h>
#include <nlohmann/json.hpp>

#include <chrono>
#include <iostream>
#include <map>
#include <optional>
#include <set>
#include <string>
#include <vector>

using json = nlohmann::json;
using namespace winrt;
namespace WGC = winrt::Windows::Graphics::Capture;
namespace WGI = winrt::Windows::Graphics::Imaging;
namespace D3D = winrt::Windows::Graphics::DirectX::Direct3D11;

static constexpr int kProtocol = 1;
static constexpr long long kMaxTicketLifetimeNs = 5'000'000'000LL;

struct HelperError : std::runtime_error { using std::runtime_error::runtime_error; };

static std::string narrow(const std::wstring& w) {
  if (w.empty()) return {};
  int n = WideCharToMultiByte(CP_UTF8, 0, w.data(), (int)w.size(), nullptr, 0, nullptr, nullptr);
  std::string s(n, '\0');
  WideCharToMultiByte(CP_UTF8, 0, w.data(), (int)w.size(), s.data(), n, nullptr, nullptr);
  return s;
}
static std::wstring widen(const std::string& s) {
  if (s.empty()) return {};
  int n = MultiByteToWideChar(CP_UTF8, 0, s.data(), (int)s.size(), nullptr, 0);
  std::wstring w(n, L'\0');
  MultiByteToWideChar(CP_UTF8, 0, s.data(), (int)s.size(), w.data(), n);
  return w;
}
static std::string bstr(BSTR b) { std::string s = b ? narrow(std::wstring(b, SysStringLen(b))) : ""; SysFreeString(b); return s; }

static std::string role_name(CONTROLTYPEID t) {
  switch (t) {
    case UIA_ButtonControlTypeId: return "button";
    case UIA_EditControlTypeId: return "textbox";
    case UIA_TextControlTypeId: return "label";
    case UIA_CheckBoxControlTypeId: return "checkbox";
    case UIA_RadioButtonControlTypeId: return "radio";
    case UIA_ComboBoxControlTypeId: return "combobox";
    case UIA_WindowControlTypeId: return "window";
    case UIA_GroupControlTypeId: return "group";
    case UIA_PaneControlTypeId: return "group";
    case UIA_HyperlinkControlTypeId: return "link";
    case UIA_MenuItemControlTypeId: return "menuitem";
    case UIA_ListControlTypeId: return "list";
    case UIA_ListItemControlTypeId: return "listitem";
    case UIA_TableControlTypeId: case UIA_DataGridControlTypeId: return "table";
    case UIA_TabControlTypeId: return "tablist";
    case UIA_TabItemControlTypeId: return "tab";
    case UIA_DocumentControlTypeId: return "document";
    case UIA_SpinnerControlTypeId: return "spinbutton";
    default: return "unknown";
  }
}

static std::string hmac_sha256_hex(const std::vector<uint8_t>& key, const std::string& msg) {
  BCRYPT_ALG_HANDLE alg{}; BCRYPT_HASH_HANDLE h{};
  if (BCryptOpenAlgorithmProvider(&alg, BCRYPT_SHA256_ALGORITHM, nullptr, BCRYPT_ALG_HANDLE_HMAC_FLAG) != 0) throw HelperError("bcrypt open");
  BCryptCreateHash(alg, &h, nullptr, 0, (PUCHAR)key.data(), (ULONG)key.size(), 0);
  BCryptHashData(h, (PUCHAR)msg.data(), (ULONG)msg.size(), 0);
  uint8_t out[32]; BCryptFinishHash(h, out, 32, 0);
  BCryptDestroyHash(h); BCryptCloseAlgorithmProvider(alg, 0);
  static const char* hx = "0123456789abcdef"; std::string s;
  for (auto b : out) { s += hx[b >> 4]; s += hx[b & 15]; }
  return s;
}

static long long mono_ns() {
  return std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now().time_since_epoch()).count();
}

class Helper {
 public:
  Helper() {
    check_hresult(CoCreateInstance(CLSID_CUIAutomation8, nullptr, CLSCTX_INPROC_SERVER, IID_PPV_ARGS(uia_.put())));
  }

  json handle(const json& msg) {
    std::string op = msg.value("op", "");
    if (op == "hello") {
      if (msg.value("protocol", 0) != kProtocol) throw HelperError("ValueError: protocol mismatch");
      std::string hex = msg.at("key").get<std::string>(); key_.clear();
      for (size_t i = 0; i + 1 < hex.size(); i += 2) key_.push_back((uint8_t)std::stoi(hex.substr(i, 2), nullptr, 16));
      return {{"helper", "windows-uia"}, {"version", kProtocol}, {"os", "windows"}, {"session", "desktop"}};
    }
    if (key_.empty()) throw HelperError("PermissionError: hello required");
    if (op == "capabilities") return {{"report", report()}};
    if (op == "observe") return {{"observation", observe(msg.value("target", json::object()), msg.value("budget", json::object()))}};
    if (op == "lease") { lease_ = {msg.at("token").get<std::string>(), msg.at("epoch").get<long long>()}; return json::object(); }
    if (op == "revoke") { lease_.reset(); return json::object(); }
    if (op == "release_all_input") { release_all_input(); return json::object(); }
    if (op == "dispatch") return dispatch(msg);
    if (op == "capture") return capture(msg.value("target", json::object()));
    if (op == "shutdown") return {{"bye", true}};
    throw HelperError("ValueError: unknown op " + op);
  }

 private:
  com_ptr<IUIAutomation> uia_;
  std::vector<uint8_t> key_;
  std::optional<std::pair<std::string, long long>> lease_;
  std::set<std::string> used_;
  std::map<std::string, com_ptr<IUIAutomationElement>> nodes_;
  long long scene_revision_ = 0;
  HWND last_hwnd_ = nullptr;

  static json cap(const char* n, bool ok, const std::string& yes, const std::string& no, bool denied = false) {
    return {{"name", n}, {"status", ok ? "supported" : (denied ? "denied" : "unavailable")}, {"reason", ok ? yes : no}, {"validated_on_target", false}};
  }

  json report() {
    bool wgc = false; try { wgc = WGC::GraphicsCaptureSession::IsSupported(); } catch (...) {}
    bool ocr = false; try { ocr = winrt::Windows::Media::Ocr::OcrEngine::TryCreateFromUserProfileLanguages() != nullptr; } catch (...) {}
    json caps = json::array({
      cap("structural_read", true, "UI Automation (same or lower integrity targets only; UIPI enforced)", ""),
      cap("semantic_action", true, "UIA Invoke/Value/SetFocus patterns", ""),
      cap("screen_capture", wgc, std::string("Windows.Graphics.Capture (system capture border shown); ") +
          (ocr ? "Windows.Media.Ocr available for a user-profile language" : "no installed Windows.Media.Ocr language"),
          "Windows.Graphics.Capture not supported on this build"),
      cap("pointer_input", false, "", "coordinate SendInput not enabled in this preview; semantic UIA actions only"),
      cap("keyboard_input", true, "SendInput for allowlisted keys to the focused element (UIPI applies)", ""),
      cap("focus_observation", true, "IUIAutomation::GetFocusedElement (polled)", ""),
      cap("user_input_observation", false, "", "no low-level hooks; explicit control session + stop instead"),
      cap("overlay", false, "", "no overlay; the accessible task panel is the indicator"),
      cap("offline_speech", false, "", "provided by the Sentinel shell"),
    });
    // CapabilityReport is a strict schema: extra keys make the whole report invalid on the coordinator side.
    return {{"backend", "windows-uia"}, {"os_family", "windows"}, {"session", "desktop"}, {"is_fixture", false}, {"capabilities", caps}};
  }

  HWND find_window(const json& target) {
    struct Ctx { DWORD pid; std::wstring title; HWND found; } ctx{(DWORD)target.value("pid", 0), widen(target.value("app_name", "")), nullptr};
    EnumWindows([](HWND h, LPARAM lp) -> BOOL {
      auto* c = reinterpret_cast<Ctx*>(lp);
      if (!IsWindowVisible(h)) return TRUE;
      DWORD pid = 0; GetWindowThreadProcessId(h, &pid);
      wchar_t buf[512]{}; GetWindowTextW(h, buf, 511);
      // A pid is authoritative: never fall back to a same-titled window of another process.
      if (c->pid) {
        if (pid != c->pid) return TRUE;
        if (!c->found) c->found = h;
        if (c->title.empty() || c->title == buf) { c->found = h; return FALSE; }
        return TRUE;
      }
      if (!c->title.empty() && c->title == buf) { c->found = h; return FALSE; }
      return TRUE;
    }, reinterpret_cast<LPARAM>(&ctx));
    return ctx.found;
  }

  json observe(const json& target, const json& budget) {
    long long t0 = mono_ns();
    HWND hwnd = find_window(target);
    if (!hwnd) throw HelperError("LookupError: target window not found");
    last_hwnd_ = hwnd;
    com_ptr<IUIAutomationElement> root;
    check_hresult(uia_->ElementFromHandle(hwnd, root.put()));
    com_ptr<IUIAutomationTreeWalker> walker;
    check_hresult(uia_->get_ControlViewWalker(walker.put()));
    com_ptr<IUIAutomationElement> focused; uia_->GetFocusedElement(focused.put());
    int max_nodes = budget.value("max_nodes", 1500), max_depth = budget.value("max_depth", 40);
    long long max_ns = (long long)budget.value("max_ms", 2000) * 1'000'000;
    ++scene_revision_; nodes_.clear();
    json out = json::array(); bool truncated = false; json focused_id = nullptr;
    struct Item { com_ptr<IUIAutomationElement> el; int depth; std::string parent; std::string container; };
    std::vector<Item> stack{{root, 0, "", ""}};
    while (!stack.empty()) {
      if ((int)out.size() >= max_nodes || mono_ns() - t0 > max_ns) { truncated = true; break; }
      Item it = stack.back(); stack.pop_back();
      CONTROLTYPEID ct = 0; it.el->get_CurrentControlType(&ct);
      BSTR bn = nullptr; it.el->get_CurrentName(&bn); std::string name = bstr(bn);
      BOOL is_pwd = FALSE; it.el->get_CurrentIsPassword(&is_pwd);
      BOOL enabled = TRUE; it.el->get_CurrentIsEnabled(&enabled);
      BOOL offscreen = FALSE; it.el->get_CurrentIsOffscreen(&offscreen);
      std::string role = is_pwd ? "password" : role_name(ct);
      std::string nid = "w" + std::to_string(scene_revision_) + "-" + std::to_string(out.size());
      json states = json::array();
      if (focused) { BOOL same = FALSE; uia_->CompareElements(focused.get(), it.el.get(), &same); if (same) { states.push_back("focused"); focused_id = nid; } }
      if (!enabled) states.push_back("disabled");
      if (offscreen) states.push_back("hidden");
      json actions = json::array(); json value = nullptr;
      com_ptr<IUIAutomationInvokePattern> inv;
      if (SUCCEEDED(it.el->GetCurrentPatternAs(UIA_InvokePatternId, IID_PPV_ARGS(inv.put()))) && inv) actions.push_back("invoke");
      com_ptr<IUIAutomationValuePattern> val;
      if (SUCCEEDED(it.el->GetCurrentPatternAs(UIA_ValuePatternId, IID_PPV_ARGS(val.put()))) && val) {
        BOOL ro = TRUE; val->get_CurrentIsReadOnly(&ro);
        if (!ro && !is_pwd) actions.push_back("set_value");
        if (!is_pwd) { BSTR bv = nullptr; val->get_CurrentValue(&bv); value = bstr(bv).substr(0, 4000); }
      }
      RECT rc{}; json bounds = nullptr;
      if (SUCCEEDED(it.el->get_CurrentBoundingRectangle(&rc)) && rc.right > rc.left && rc.bottom > rc.top) {
        // UIA reports physical screen pixels for per-monitor DPI-aware clients; the helper is
        // PMv2-aware (manifest/SetProcessDpiAwarenessContext), so bounds are virtual-screen pixels.
        bounds = {{"x", rc.left}, {"y", rc.top}, {"w", rc.right - rc.left}, {"h", rc.bottom - rc.top}, {"space", "global_desktop"}};
      }
      json node = {{"node_id", nid}, {"role", role}, {"name", name.substr(0, 4000)}, {"source", "uia"},
                   {"container_name", it.container.substr(0, 256)}, {"states", states}, {"actions", actions},
                   {"sensitivity", is_pwd ? "protected" : "normal"}, {"reading_index", out.size()},
                   {"source_ref", ("uia:" + std::to_string(scene_revision_) + ":" + std::to_string(out.size())).substr(0, 256)}};
      if (!it.parent.empty()) node["parent"] = it.parent;
      if (!value.is_null()) node["value"] = value;
      if (!bounds.is_null()) node["bounds"] = bounds;
      out.push_back(node);
      nodes_[nid] = it.el;
      if (it.depth >= max_depth) { truncated = true; continue; }
      std::string next_container = ((role == "group" || role == "window") && !name.empty()) ? name : it.container;
      std::vector<Item> kids;
      com_ptr<IUIAutomationElement> c; walker->GetFirstChildElement(it.el.get(), c.put());
      while (c && kids.size() < 500) {
        kids.push_back({c, it.depth + 1, nid, next_container});
        com_ptr<IUIAutomationElement> n; walker->GetNextSiblingElement(c.get(), n.put()); c = n;
      }
      for (auto k = kids.rbegin(); k != kids.rend(); ++k) stack.push_back(*k);
    }
    DWORD pid = 0; GetWindowThreadProcessId(hwnd, &pid);
    wchar_t title[512]{}; GetWindowTextW(hwnd, title, 511);
    return {{"os_family", "windows"}, {"session", "desktop"}, {"backend", "windows-uia"}, {"pid", pid},
            {"app_identity", target.contains("app_name") ? target["app_name"].get<std::string>() : narrow(title)},
            {"window_id", std::to_string((uintptr_t)hwnd)}, {"scene_revision", scene_revision_}, {"transform_revision", 1},
            {"transform_known", true}, {"permission", {{"structural", "supported"}, {"capture", "supported"}, {"input", "supported"}}},
            {"sources", {"uia"}}, {"nodes", out}, {"focused_node", focused_id}, {"truncated", truncated},
            {"coverage_notes", json::array({"Elevated (higher-integrity) windows are not accessible by design (UIPI)."})},
            {"age_ms", (mono_ns() - t0) / 1e6}};
  }

  static std::string num(const json& v) { return v.is_string() ? v.get<std::string>() : v.dump(); }

  void verify_ticket(const json& t) {
    std::string in = t.at("ticket_id").get<std::string>() + "|" + t.at("task_id").get<std::string>() + "|" +
                     t.at("step_id").get<std::string>() + "|" + t.at("digest").get<std::string>() + "|" +
                     t.at("lease_token").get<std::string>() + "|" + num(t.at("lease_epoch")) + "|" +
                     num(t.at("issued_ns")) + "|" + num(t.at("expires_ns")) + "|" + (t.value("idempotent", false) ? "1" : "0");
    std::string expect = hmac_sha256_hex(key_, in), given = t.value("mac", "");
    size_t diff = expect.size() ^ given.size();
    for (size_t i = 0; i < expect.size() && i < given.size(); ++i) diff |= (unsigned)(expect[i] ^ given[i]);
    if (diff) throw HelperError("PermissionError: ticket MAC invalid");
    if (!lease_ || lease_->first != t.at("lease_token").get<std::string>() || lease_->second != t.at("lease_epoch").get<long long>())
      throw HelperError("PermissionError: lease revoked or not current in helper");
    if (t.at("expires_ns").get<long long>() - t.at("issued_ns").get<long long>() > kMaxTicketLifetimeNs)
      throw HelperError("PermissionError: ticket lifetime exceeds helper bound");
    auto id = t.at("ticket_id").get<std::string>();
    if (used_.count(id)) throw HelperError("PermissionError: ticket already used");
    used_.insert(id);
  }

  json dispatch(const json& msg) {
    verify_ticket(msg.at("ticket"));
    if (msg.value("scene_revision", -1LL) != scene_revision_) throw HelperError("PermissionError: node belongs to an older observation epoch");
    auto it = nodes_.find(msg.value("node_id", ""));
    if (it == nodes_.end()) throw HelperError("PermissionError: unknown node for this epoch");
    auto& el = it->second;
    std::string kind = msg.at("step").value("kind", "");
    json params = msg.at("step").value("params", json::object());
    std::string detail;
    if (kind == "set_value") {
      com_ptr<IUIAutomationValuePattern> v;
      if (FAILED(el->GetCurrentPatternAs(UIA_ValuePatternId, IID_PPV_ARGS(v.put()))) || !v) throw HelperError("PermissionError: no ValuePattern");
      BSTR b = SysAllocString(widen(params.value("value", "")).c_str());
      HRESULT hr = v->SetValue(b); SysFreeString(b);
      if (FAILED(hr)) throw HelperError("PermissionError: ValuePattern.SetValue failed; nothing applied");
      detail = "ValuePattern.SetValue";
    } else if (kind == "invoke") {
      com_ptr<IUIAutomationInvokePattern> p;
      if (FAILED(el->GetCurrentPatternAs(UIA_InvokePatternId, IID_PPV_ARGS(p.put()))) || !p) throw HelperError("PermissionError: no InvokePattern");
      if (FAILED(p->Invoke())) throw HelperError("PermissionError: Invoke failed");
      detail = "InvokePattern.Invoke";
    } else if (kind == "focus") {
      if (FAILED(el->SetFocus())) throw HelperError("PermissionError: SetFocus failed");
      detail = "SetFocus";
    } else if (kind == "key") {
      if (FAILED(el->SetFocus())) throw HelperError("PermissionError: SetFocus failed");
      send_key(params.value("key", "")); detail = "SendInput key";
    } else {
      throw HelperError("PermissionError: " + kind + " not allowlisted in Windows helper");
    }
    return {{"receipt", {{"result", "dispatched"}, {"effect", "known_ok"}, {"detail", detail}}}};
  }

  void send_key(const std::string& key) {
    static const std::map<std::string, int> vk = {{"Tab", VK_TAB}, {"Enter", VK_RETURN}, {"Return", VK_RETURN}, {"Space", VK_SPACE},
      {"Escape", VK_ESCAPE}, {"Up", VK_UP}, {"Down", VK_DOWN}, {"Left", VK_LEFT}, {"Right", VK_RIGHT}, {"Home", VK_HOME},
      {"End", VK_END}, {"PageUp", VK_PRIOR}, {"PageDown", VK_NEXT}};
    std::string base = key; bool shift = false;
    if (key.rfind("Shift+", 0) == 0) { shift = true; base = key.substr(6); }
    auto f = vk.find(base); if (f == vk.end()) throw HelperError("PermissionError: key not allowlisted");
    std::vector<INPUT> in;
    auto add = [&](WORD k, bool up) { INPUT i{}; i.type = INPUT_KEYBOARD; i.ki.wVk = k; i.ki.dwFlags = up ? KEYEVENTF_KEYUP : 0; in.push_back(i); };
    if (shift) add(VK_SHIFT, false);
    const WORD code = static_cast<WORD>(f->second);
    add(code, false); add(code, true);
    if (shift) add(VK_SHIFT, true);
    if (SendInput((UINT)in.size(), in.data(), sizeof(INPUT)) != in.size()) throw HelperError("PermissionError: SendInput blocked (UIPI or secure desktop)");
  }

  void release_all_input() {
    std::vector<INPUT> in;
    for (int k : {VK_SHIFT, VK_CONTROL, VK_MENU, VK_LWIN, VK_RWIN}) { INPUT i{}; i.type = INPUT_KEYBOARD; i.ki.wVk = static_cast<WORD>(k); i.ki.dwFlags = KEYEVENTF_KEYUP; in.push_back(i); }
    for (DWORD f : {MOUSEEVENTF_LEFTUP, MOUSEEVENTF_RIGHTUP, MOUSEEVENTF_MIDDLEUP}) { INPUT i{}; i.type = INPUT_MOUSE; i.mi.dwFlags = f; in.push_back(i); }
    SendInput((UINT)in.size(), in.data(), sizeof(INPUT));
  }

  json capture(const json& target) {
    HWND hwnd = target.empty() ? last_hwnd_ : find_window(target);
    if (!hwnd) throw HelperError("LookupError: no target window for capture");
    if (!WGC::GraphicsCaptureSession::IsSupported()) throw HelperError("PermissionError: Windows.Graphics.Capture unsupported");
    long long t0 = mono_ns();
    com_ptr<ID3D11Device> d3d;
    check_hresult(D3D11CreateDevice(nullptr, D3D_DRIVER_TYPE_HARDWARE, nullptr, D3D11_CREATE_DEVICE_BGRA_SUPPORT, nullptr, 0,
                                    D3D11_SDK_VERSION, d3d.put(), nullptr, nullptr));
    com_ptr<IDXGIDevice> dxgi = d3d.as<IDXGIDevice>();
    com_ptr<::IInspectable> insp;
    check_hresult(CreateDirect3D11DeviceFromDXGIDevice(dxgi.get(), insp.put()));
    auto device = insp.as<D3D::IDirect3DDevice>();
    auto interop = get_activation_factory<WGC::GraphicsCaptureItem, IGraphicsCaptureItemInterop>();
    WGC::GraphicsCaptureItem item{nullptr};
    check_hresult(interop->CreateForWindow(hwnd, guid_of<WGC::GraphicsCaptureItem>(), put_abi(item)));
    auto pool = WGC::Direct3D11CaptureFramePool::CreateFreeThreaded(device, winrt::Windows::Graphics::DirectX::DirectXPixelFormat::B8G8R8A8UIntNormalized, 1, item.Size());
    auto session = pool.CreateCaptureSession(item);
    HANDLE ev = CreateEventW(nullptr, TRUE, FALSE, nullptr);
    WGC::Direct3D11CaptureFrame frame{nullptr};
    auto token = pool.FrameArrived([&](auto& p, auto&) { if (!frame) { frame = p.TryGetNextFrame(); SetEvent(ev); } });
    session.StartCapture();
    DWORD w = WaitForSingleObject(ev, 3000);
    session.Close(); pool.FrameArrived(token); CloseHandle(ev);
    if (w != WAIT_OBJECT_0 || !frame) { pool.Close(); throw HelperError("TimeoutError: no frame within 3 s"); }
    auto bmp = WGI::SoftwareBitmap::CreateCopyFromSurfaceAsync(frame.Surface()).get();
    winrt::Windows::Storage::Streams::InMemoryRandomAccessStream stream;
    auto enc = WGI::BitmapEncoder::CreateAsync(WGI::BitmapEncoder::PngEncoderId(), stream).get();
    enc.SetSoftwareBitmap(bmp); enc.FlushAsync().get();
    winrt::Windows::Storage::Streams::Buffer buf((uint32_t)stream.Size());
    stream.Seek(0); stream.ReadAsync(buf, buf.Capacity(), winrt::Windows::Storage::Streams::InputStreamOptions::None).get();
    auto b64 = winrt::Windows::Security::Cryptography::CryptographicBuffer::EncodeToBase64String(buf);
    json lines = json::array();
    if (auto engine = winrt::Windows::Media::Ocr::OcrEngine::TryCreateFromUserProfileLanguages()) {
      auto gray = WGI::SoftwareBitmap::Convert(bmp, WGI::BitmapPixelFormat::Bgra8, WGI::BitmapAlphaMode::Premultiplied);
      auto res = engine.RecognizeAsync(gray).get();
      for (auto const& line : res.Lines()) {
        double x0 = 1e9, y0 = 1e9, x1 = 0, y1 = 0;
        for (auto const& word : line.Words()) { auto r = word.BoundingRect(); x0 = (std::min)(x0, (double)r.X); y0 = (std::min)(y0, (double)r.Y); x1 = (std::max)(x1, (double)(r.X + r.Width)); y1 = (std::max)(y1, (double)(r.Y + r.Height)); }
        lines.push_back({{"text", narrow(std::wstring(line.Text()))}, {"x", x0}, {"y", y0}, {"w", x1 - x0}, {"h", y1 - y0}});
      }
    }
    RECT wr{}; GetWindowRect(hwnd, &wr);
    auto size = frame.ContentSize(); frame.Close(); pool.Close();
    return {{"png_b64", narrow(std::wstring(b64))}, {"width", size.Width}, {"height", size.Height}, {"scale", 1.0},
            {"origin", {wr.left, wr.top}}, {"ocr_lines", lines}, {"ocr_space", "screenshot_px"}, {"age_ms", (mono_ns() - t0) / 1e6}};
  }
};

int main() {
  SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2);
  winrt::init_apartment(winrt::apartment_type::multi_threaded);
  std::ios::sync_with_stdio(false);
  Helper helper;
  std::string line;
  while (std::getline(std::cin, line)) {
    json msg;
    try { msg = json::parse(line); } catch (...) { continue; }
    json resp;
    try {
      resp = helper.handle(msg);
      resp["ok"] = true;
    } catch (const std::exception& e) {
      resp = {{"ok", false}, {"error", std::string(e.what()).substr(0, 500)}};
    } catch (const winrt::hresult_error& e) {
      resp = {{"ok", false}, {"error", "HRESULT " + narrow(std::wstring(e.message()))}};
    }
    resp["id"] = msg.contains("id") ? msg["id"] : json(nullptr);
    std::cout << resp.dump() << "\n" << std::flush;
    if (msg.value("op", "") == "shutdown") break;
  }
  return 0;
}
