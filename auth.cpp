#include "auth.hpp"
#include "input.hpp"
#include "storage.hpp"
#include <openssl/evp.h>
#include <openssl/rand.h>
#include <openssl/crypto.h>
#include <array>
#include <cstring>
#include <iostream>
#include <stdexcept>
#include <sys/file.h>
#include <sys/stat.h>
#include <unistd.h>
#include <fcntl.h>
#include "system_auth.hpp"
using namespace std;

using Salt = array<unsigned char, 16>;
using Hash = array<unsigned char, 32>;
constexpr int ITERATIONS = 600000;
const string AUTH = "auth.dat";

void startSession() {
    umask(0077);
    // Блокировку автоматически снимет ОС при завершении процесса.
    static int lockFile = open(".clinic.lock", O_RDWR | O_CREAT | O_NOFOLLOW | O_CLOEXEC, 0600);
    if (lockFile < 0) throw runtime_error("Нет прав на рабочую папку");
    if (flock(lockFile, LOCK_EX | LOCK_NB))
        throw runtime_error("Эта папка уже открыта в другом экземпляре программы");
}
static Hash derive(const string& pass, const Salt& salt) {
    Hash hash{};
    if (!PKCS5_PBKDF2_HMAC(pass.data(), int(pass.size()), salt.data(), salt.size(),
                           ITERATIONS, EVP_sha256(), hash.size(), hash.data()))
        throw runtime_error("Ошибка хеширования");
    return hash;
}
static void validatePassword(const string& pass, const string& confirmation) {
    if (pass.size() < 8 || pass.size() > 64) throw invalid_argument("Длина пароля от 8 до 64 байт");
    if (pass != confirmation) throw invalid_argument("Пароли не совпадают");
}
static void savePassword(const string& pass) {
    Salt salt{};
    if (RAND_bytes(salt.data(), salt.size()) != 1) throw runtime_error("Ошибка генерации соли");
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
void resetPassword(const string& systemPassword, const string& pass, const string& confirmation) {
    validatePassword(pass, confirmation);
    // Восстановление только в собственном локальном каталоге пользователя.
    struct stat file{}, folder{};
    if (lstat(AUTH.c_str(), &file) != 0 || !S_ISREG(file.st_mode) ||
        file.st_uid != getuid() || (file.st_mode & 0022) ||
        stat(".", &folder) != 0 || folder.st_uid != getuid() || (folder.st_mode & 0022))
        throw runtime_error("Восстановление доступно только владельцу локальных данных");
    if (!confirmSystemUser(systemPassword))
        throw runtime_error("Не удалось подтвердить учётную запись Linux. Проверьте системный пароль.");
    // Только учётные данные заменяются; журналы и сводки не открываются.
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
    return CRYPTO_memcmp(hash.data(), saved.data(), saved.size()) == 0;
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
