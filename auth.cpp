#include "auth.hpp"
#include "input.hpp"
#include "storage.hpp"
#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#include <bcrypt.h>
#include <aclapi.h>
#include <vector>
#else
#include <openssl/evp.h>
#include <openssl/rand.h>
#include <openssl/crypto.h>
#include <sys/file.h>
#include <sys/stat.h>
#include <unistd.h>
#include <fcntl.h>
#endif
#include <array>
#include <cstring>
#include <iostream>
#include <stdexcept>

using namespace std;

using Salt = array<unsigned char, 16>;
using Hash = array<unsigned char, 32>;
constexpr int ITERATIONS = 600000;
const string AUTH = "auth.dat";

#ifdef _WIN32
static HANDLE lockFile = INVALID_HANDLE_VALUE;
#else
static int lockFile = -1;
#endif
void stopSession() {
#ifdef _WIN32
    if (lockFile != INVALID_HANDLE_VALUE) { CloseHandle(lockFile); lockFile = INVALID_HANDLE_VALUE; }
#else
    if (lockFile >= 0) { close(lockFile); lockFile = -1; }
#endif
}
void startSession() {
#ifdef _WIN32
    if (lockFile != INVALID_HANDLE_VALUE) return;
    lockFile = CreateFileW(L".clinic.lock", GENERIC_READ | GENERIC_WRITE, 0,
        nullptr, OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL | FILE_FLAG_OPEN_REPARSE_POINT, nullptr);
    if (lockFile == INVALID_HANDLE_VALUE)
        throw runtime_error("Не удалось открыть рабочую папку. Закройте второй экземпляр");
#else
    umask(0077);
    // Блокировку автоматически снимет ОС при завершении процесса.
    if (lockFile >= 0) return;
    lockFile = open(".clinic.lock", O_RDWR | O_CREAT | O_NOFOLLOW | O_CLOEXEC, 0600);
    if (lockFile < 0) throw runtime_error("Нет прав на рабочую папку");
    if (flock(lockFile, LOCK_EX | LOCK_NB)) {
        stopSession();
        throw runtime_error("Эта папка уже открыта в другом экземпляре программы");
    }
#endif
}
static Hash derive(const string& pass, const Salt& salt) {
    Hash hash{};
#ifdef _WIN32
    BCRYPT_ALG_HANDLE alg = nullptr;
    if (BCryptOpenAlgorithmProvider(&alg, BCRYPT_SHA256_ALGORITHM, nullptr, BCRYPT_ALG_HANDLE_HMAC_FLAG) != 0)
        throw runtime_error("Ошибка хеширования");
    const auto rc = BCryptDeriveKeyPBKDF2(alg,
        reinterpret_cast<PUCHAR>(const_cast<char*>(pass.data())), static_cast<ULONG>(pass.size()),
        const_cast<PUCHAR>(salt.data()), static_cast<ULONG>(salt.size()), ITERATIONS,
        hash.data(), static_cast<ULONG>(hash.size()), 0);
    BCryptCloseAlgorithmProvider(alg, 0);
    if (rc != 0) throw runtime_error("Ошибка хеширования");
#else
    if (!PKCS5_PBKDF2_HMAC(pass.data(), int(pass.size()), salt.data(), salt.size(),
                           ITERATIONS, EVP_sha256(), hash.size(), hash.data()))
        throw runtime_error("Ошибка хеширования");
#endif
    return hash;
}
static void validatePassword(const string& pass, const string& confirmation) {
    if (pass.size() < 8 || pass.size() > 64) throw invalid_argument("Длина пароля от 8 до 64 байт");
    if (pass != confirmation) throw invalid_argument("Пароли не совпадают");
}
static void savePassword(const string& pass) {
    Salt salt{};
#ifdef _WIN32
    if (BCryptGenRandom(nullptr, salt.data(), static_cast<ULONG>(salt.size()), BCRYPT_USE_SYSTEM_PREFERRED_RNG) != 0)
        throw runtime_error("Ошибка генерации соли");
#else
    if (RAND_bytes(salt.data(), salt.size()) != 1) throw runtime_error("Ошибка генерации соли");
#endif
    Hash hash = derive(pass, salt);
    const auto temp = AUTH + ".tmp";
    if (filesystem::is_symlink(temp)) throw runtime_error("Недопустимый временный файл");
    ofstream out(temp, ios::binary | ios::trunc);
    out.write("AUT1", 4);
    putLE(out, 1, 2);
    putLE(out, ITERATIONS, 4);
    out.write(reinterpret_cast<char*>(salt.data()), salt.size());
    out.write(reinterpret_cast<char*>(hash.data()), hash.size());
    out.close();
    if (!out) throw runtime_error("Не удалось сохранить учётные данные");
    syncReplace(temp, AUTH);
}
void registerUser(const string& pass, const string& confirmation) {
    if (filesystem::exists(AUTH)) throw runtime_error("Пароль уже создан");
    if (filesystem::exists(MAIN_FILE) || filesystem::exists(PRIVATE_FILE))
        throw runtime_error("Отсутствует auth.dat. Восстановите файл из копии");
    validatePassword(pass, confirmation);
    savePassword(pass);
}
#ifdef _WIN32
// На Windows данные GUI находятся в личной папке LocalAppData.
// Владельцем созданных файлов может быть как пользователь, так и SID
// владельца по умолчанию из токена Windows (например, при повышении прав).
static bool ownedByCurrentUser(const wchar_t* name, bool directory) {
    DWORD attrs = GetFileAttributesW(name);
    if (attrs == INVALID_FILE_ATTRIBUTES || (attrs & FILE_ATTRIBUTE_REPARSE_POINT) ||
        ((attrs & FILE_ATTRIBUTE_DIRECTORY) != 0) != directory) return false;
    HANDLE token = nullptr;
    if (!OpenProcessToken(GetCurrentProcess(), TOKEN_QUERY, &token)) return false;
    auto readToken = [&](TOKEN_INFORMATION_CLASS kind) {
        DWORD size = 0;
        GetTokenInformation(token, kind, nullptr, 0, &size);
        vector<unsigned char> data(size);
        if (!size || !GetTokenInformation(token, kind, data.data(), size, &size))
            data.clear();
        return data;
    };
    auto user = readToken(TokenUser);
    auto defaultOwner = readToken(TokenOwner);
    CloseHandle(token);
    if (user.empty()) return false;
    PSID owner = nullptr;
    PSECURITY_DESCRIPTOR descriptor = nullptr;
    auto absolute = (directory ? filesystem::current_path() : filesystem::absolute(filesystem::path(name))).wstring();
    DWORD rc = GetNamedSecurityInfoW(absolute.data(), SE_FILE_OBJECT,
        OWNER_SECURITY_INFORMATION, &owner, nullptr, nullptr, nullptr, &descriptor);
    bool owned = rc == ERROR_SUCCESS && owner &&
        EqualSid(owner, reinterpret_cast<TOKEN_USER*>(user.data())->User.Sid);
    // Не доверяем произвольным группам: только штатному владельцу токена,
    // если эта группа действительно включена в текущем сеансе.
    if (!owned && rc == ERROR_SUCCESS && owner && !defaultOwner.empty() &&
        EqualSid(owner, reinterpret_cast<TOKEN_OWNER*>(defaultOwner.data())->Owner)) {
        BOOL member = FALSE;
        owned = CheckTokenMembership(nullptr, owner, &member) && member;
    }
    if (descriptor) LocalFree(descriptor);
    return owned;
}
#endif
void resetPassword(const string& pass, const string& confirmation) {
    validatePassword(pass, confirmation);
    // В учебном локальном приложении доверяем уже открытой сессии ОС,
    // но не меняем пароль чужого файла или данных в общем каталоге Linux.
#ifdef _WIN32
    if (!ownedByCurrentUser(L"auth.dat", false) || !ownedByCurrentUser(L".", true))
#else
    struct stat file{}, folder{};
    if (lstat(AUTH.c_str(), &file) != 0 || !S_ISREG(file.st_mode) ||
        file.st_uid != getuid() || (file.st_mode & 0022) ||
        stat(".", &folder) != 0 || folder.st_uid != getuid() || (folder.st_mode & 0022))
#endif
        throw runtime_error("Восстановление доступно только владельцу локальных данных");
    // Подменяется только auth.dat. Файлы журнала и сводок сохраняются.
    savePassword(pass);
}
bool checkPassword(const string& pass) {
    if (pass.size() < 8 || pass.size() > 64) return false;
    ifstream in(AUTH, ios::binary);
    char magic[4];
    in.read(magic, 4);
    if (!in || memcmp(magic, "AUT1", 4) || getLE(in, 2) != 1 ||
        getLE(in, 4) != ITERATIONS || filesystem::file_size(AUTH) != 58)
        throw runtime_error("Повреждён файл учётных данных");
    Salt salt{};
    Hash saved{};
    in.read(reinterpret_cast<char*>(salt.data()), salt.size());
    in.read(reinterpret_cast<char*>(saved.data()), saved.size());
    if (!in) throw runtime_error("Ошибка чтения учётных данных");
    Hash hash = derive(pass, salt);
#ifdef _WIN32
    volatile unsigned char diff = 0;
    for (size_t i = 0; i < hash.size(); ++i) diff = static_cast<unsigned char>(diff | (hash[i] ^ saved[i]));
    return diff == 0;
#else
    return CRYPTO_memcmp(hash.data(), saved.data(), saved.size()) == 0;
#endif
}
bool authenticate() {
    while (!filesystem::exists(AUTH)) {
        auto pass = password("Создайте пароль (8–64 байта): ");
        auto repeat = password("Повторите пароль: ");
        try {
            registerUser(pass, repeat);
            cout << "Учётные данные сохранены.\n";
        } catch (const invalid_argument& e) { cout << e.what() << '\n'; }
    }
    do {
        if (checkPassword(password("Введите пароль: "))) {
            cout << "Вход выполнен.\n";
            return true;
        }
        cout << "Неверный пароль.\n";
    } while (confirm("Повторить ввод?"));
    return false;
}
