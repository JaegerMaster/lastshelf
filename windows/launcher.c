/* LastShelf.exe: opens The Last Shelf on Windows without installing anything.
 *
 * The program is Python. This exe carries, in an ordinary zip (the resource named PROGRAM, which 7-Zip can open), the
 * official Python libraries with their signatures and the app's .py files as they are in this repository.
 * It puts them once in  %LOCALAPPDATA%\TheLastShelf\app\<version>-<hash>  and runs start.py from there.
 * This launcher asks for no admin rights and does not touch the registry or the network. Your books and settings are
 * never in that folder.
 */
#include <windows.h>
#include <shellapi.h>
#include <shlobj.h>
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <wchar.h>
#include <zlib.h>

#define PATHS 1024

static int fail(const wchar_t *what, const wchar_t *detail)
{
    wchar_t t[PATHS + 400];
    _snwprintf(t, PATHS + 399, L"The Last Shelf could not start.\n\n%ls\n%ls\n\nWindows error %lu", what, detail, GetLastError());
    t[PATHS + 399] = 0;
    MessageBoxW(NULL, t, L"The Last Shelf", MB_OK | MB_ICONERROR);
    return 1;
}

static const unsigned char *resource(const wchar_t *name, DWORD *size)
{
    HRSRC r = FindResourceW(NULL, name, RT_RCDATA);
    HGLOBAL h = r ? LoadResource(NULL, r) : NULL;
    *size = r ? SizeofResource(NULL, r) : 0;
    return h ? LockResource(h) : NULL;
}

static uint32_t u16(const unsigned char *p) { return p[0] | p[1] << 8; }
static uint32_t u32(const unsigned char *p) { return u16(p) | u16(p + 2) << 16; }

/* Creates the folders that lead to the file. */
static void folders(wchar_t *path)
{
    for (wchar_t *p = path + 3; *p; p++)
        if (*p == L'\\') { *p = 0; CreateDirectoryW(path, NULL); *p = L'\\'; }
}

static int save(const wchar_t *path, const unsigned char *data, uint32_t size)
{
    wchar_t tmp[PATHS + 32];
    _snwprintf(tmp, PATHS + 31, L"%ls.%lu.tmp", path, GetCurrentProcessId());
    tmp[PATHS + 31] = 0;
    HANDLE f = CreateFileW(tmp, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
    if (f == INVALID_HANDLE_VALUE) return 0;
    DWORD done = 0;
    int ok = WriteFile(f, data, size, &done, NULL) && done == size;
    CloseHandle(f);
    for (int i = 0; ok && i < 20; i++) {        /* an antivirus may be reading the file */
        if (MoveFileExW(tmp, path, MOVEFILE_REPLACE_EXISTING)) return 1;
        Sleep(100);
    }
    DeleteFileW(tmp);
    return 0;
}

/* Every file of the zip that is missing in the folder, or has another size, is written again. */
static int unpack(const unsigned char *zip, uint32_t len, const wchar_t *dir, wchar_t *bad)
{
    if (len < 22) return 0;
    const unsigned char *end = zip + len - 22;
    while (end > zip && u32(end) != 0x06054b50) end--;
    if (u32(end) != 0x06054b50) return 0;
    uint32_t n = u16(end + 10), at = u32(end + 16);
    for (uint32_t i = 0; i < n; i++) {
        if (at > len - 46 || u32(zip + at) != 0x02014b50) return 0;
        const unsigned char *c = zip + at;
        uint32_t method = u16(c + 10), crc = u32(c + 16), csize = u32(c + 20), size = u32(c + 24);
        uint32_t nlen = u16(c + 28), local = u32(c + 42);
        char name[512];
        if (nlen == 0 || nlen >= sizeof name || at + 46 + nlen > len) return 0;
        memcpy(name, c + 46, nlen);
        name[nlen] = 0;
        at += 46 + nlen + u16(c + 30) + u16(c + 32);
        if (strstr(name, "..") || strchr(name, ':') || strchr(name, '\\') || name[0] == '/') return 0;
        for (char *p = name; *p; p++) if (*p == '/') *p = '\\';
        _snwprintf(bad, PATHS - 1, L"%ls\\%hs", dir, name);
        bad[PATHS - 1] = 0;
        if (name[nlen - 1] == '\\') continue;

        WIN32_FILE_ATTRIBUTE_DATA a;
        if (GetFileAttributesExW(bad, GetFileExInfoStandard, &a) && !a.nFileSizeHigh && a.nFileSizeLow == size) continue;
        if (local > len - 30) return 0;
        uint32_t from = local + 30 + u16(zip + local + 26) + u16(zip + local + 28);
        if (from > len || csize > len - from) return 0;
        unsigned char *out = malloc(size ? size : 1);
        if (!out) return 0;
        int ok = 0;
        if (method == 0 && csize == size) {
            memcpy(out, zip + from, size);
            ok = 1;
        } else if (method == 8) {
            z_stream z = {0};
            z.next_in = (unsigned char *)zip + from; z.avail_in = csize;
            z.next_out = out; z.avail_out = size;
            if (inflateInit2(&z, -15) == Z_OK) {
                ok = inflate(&z, Z_FINISH) == Z_STREAM_END && z.total_out == size;
                inflateEnd(&z);
            }
        }
        ok = ok && crc32(0, out, size) == crc;
        if (ok) { folders(bad); ok = save(bad, out, size); }
        free(out);
        if (!ok) return 0;
    }
    return 1;
}

int WINAPI wWinMain(HINSTANCE me, HINSTANCE prev, wchar_t *line, int show)
{
    (void)me; (void)prev; (void)line; (void)show;
    wchar_t exe[PATHS], base[MAX_PATH], dir[PATHS], file[PATHS], script[PATHS];
    DWORD zlen, vlen;
    SetDllDirectoryW(L"");  /* libraries come only from Windows and from our folder */
    const unsigned char *zip = resource(L"PROGRAM", &zlen), *ver = resource(L"PROGRAMID", &vlen);
    DWORD got = GetModuleFileNameW(NULL, exe, PATHS);
    if (!zip || !ver || !got || got >= PATHS) return fail(L"The file is damaged. Download it again.", L"");
    if (FAILED(SHGetFolderPathW(NULL, CSIDL_LOCAL_APPDATA, NULL, 0, base))) return fail(L"There is no local folder for your user.", L"");
    _snwprintf(dir, PATHS - 1, L"%ls\\TheLastShelf\\app\\%.*hs", base, (int)vlen, (const char *)ver);
    dir[PATHS - 1] = 0;
    file[0] = 0;
    if (!unpack(zip, zlen, dir, file)) return fail(L"Could not write this file:", file);

    _snwprintf(file, PATHS - 1, L"%ls\\python312.dll", dir);
    HMODULE py = LoadLibraryExW(file, NULL, LOAD_WITH_ALTERED_SEARCH_PATH);
    int (*py_main)(int, wchar_t **) = py ? (int (*)(int, wchar_t **))(void *)GetProcAddress(py, "Py_Main") : NULL;
    if (!py_main) return fail(L"Could not open Python:", file);

    int argc = 0;
    wchar_t **argv = CommandLineToArgvW(GetCommandLineW(), &argc);
    wchar_t **args = calloc(argc + 3, sizeof *args);
    if (!argv || !args) return fail(L"Out of memory.", L"");
    _snwprintf(script, PATHS - 1, L"%ls\\app\\start.py", dir);
    args[0] = exe;
    args[1] = script;
    for (int i = 1; i < argc; i++) args[i + 1] = argv[i];
    return py_main(argc + 1, args);
}
