# Sentinel AE Windows helper: UI Automation structure/actions, Windows.Graphics.Capture,
# Windows.Media.Ocr. C++/WinRT (Windows SDK 10.0.19041+). Speaks the stdio JSON-lines
# helper protocol. Build:  cmake -S native/windows -B native/windows/build && cmake --build native/windows/build --config Release
cmake_minimum_required(VERSION 3.20)
project(sentinel_windows_helper CXX)
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
if(NOT WIN32)
  message(FATAL_ERROR "The Windows helper builds only on Windows")
endif()
include(FetchContent)
FetchContent_Declare(json URL https://github.com/nlohmann/json/releases/download/v3.11.3/json.tar.xz
  URL_HASH SHA256=d6c65aca6b1ed68e7a182f4757257b107ae403032760ed6ef121c9d55e81757d)
FetchContent_MakeAvailable(json)
add_executable(sentinel-windows-helper src/main.cpp)
target_compile_definitions(sentinel-windows-helper PRIVATE UNICODE _UNICODE NOMINMAX WIN32_LEAN_AND_MEAN)
target_compile_options(sentinel-windows-helper PRIVATE /EHsc /permissive- /W4 /bigobj)
target_link_libraries(sentinel-windows-helper PRIVATE nlohmann_json::nlohmann_json windowsapp uiautomationcore ole32 oleaut32 bcrypt d3d11 dxgi user32)
