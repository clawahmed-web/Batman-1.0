// BATMAN's window and the bundled CPython interpreter share this process.
// Arguments from shell file associations are never executed as interpreter options.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <string>

static int failure(const wchar_t* reason) {
    MessageBoxW(nullptr, reason, L"BATMAN Alpha", MB_ICONERROR | MB_OK);
    return 1;
}

int WINAPI wWinMain(HINSTANCE, HINSTANCE, PWSTR, int) {
    wchar_t path[32768];
    DWORD n = GetModuleFileNameW(nullptr, path, ARRAYSIZE(path));
    if (!n || n >= ARRAYSIZE(path)) return failure(L"Cannot locate BATMAN.exe.");
    std::wstring root(path, n);
    root.resize(root.find_last_of(L'\\'));
    const std::wstring runtime = root + L"\\runtime\\";
    const auto dll = runtime + L"python312.dll";
    if (!SetCurrentDirectoryW((root + L"\\app").c_str()))
        return failure(L"Extract the complete archive to a new writable folder first.");
    HMODULE python = LoadLibraryExW(dll.c_str(), nullptr,
        LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_SYSTEM32);
    if (!python) return failure(L"Cannot load the bundled Python 3.12 runtime. Extract the full ZIP.");
    using Entry = int (__cdecl *)(int, wchar_t**);
    auto run = reinterpret_cast<Entry>(GetProcAddress(python, "Py_Main"));
    if (!run) return failure(L"The runtime is damaged. Extract a fresh copy.");
    std::wstring args[] = {runtime + L"python.exe", L"-I", L"-B", L"-X", L"utf8",
                           runtime + L"start_batman.py"};
    wchar_t* argv[ARRAYSIZE(args) + 1] = {};
    for (size_t i = 0; i < ARRAYSIZE(args); ++i) argv[i] = args[i].data();
    int result = run(static_cast<int>(ARRAYSIZE(args)), argv);
    if (result) return failure(L"Startup failed. Check startup-error.txt if present, then verify your ZIP.");
    return result;
}
