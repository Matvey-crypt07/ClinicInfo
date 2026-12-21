#include "storage.hpp"
#include <stdexcept>
#include <iomanip>
#include <sstream>
#include <cstring>
#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#else
#include <fcntl.h>
#include <unistd.h>
#endif
#include <cstdio>
using namespace std;
void putLE(ostream& out, uint32_t v, int bytes) {
    for (int i = 0; i < bytes; ++i) out.put(static_cast<char>((v >> (8*i)) & 255));
    if (!out) throw runtime_error("Ошибка записи файла");
}
uint32_t getLE(istream& in, int bytes) {
    uint32_t v = 0;
    for (int i = 0; i < bytes; ++i) {
        int b = in.get(); if (b == EOF) throw runtime_error("Ошибка чтения файла");
        v |= static_cast<uint32_t>(b) << (8*i);
    }
    return v;
}
static void writeHeader(ostream& out, Header h) {
    out.write("CLN1", 4); putLE(out, 1, 2); putLE(out, h.year, 2);
    putLE(out, h.month, 1); putLE(out, h.count, 4);
}
Reader::Reader(const string& path) : in(path, ios::binary) {
    if (!in) throw runtime_error(filesystem::exists(path) ? "Не удалось открыть файл" : "Файл не найден. Создайте исходный файл");
    char magic[4]; in.read(magic, 4);
    if (!in || memcmp(magic, "CLN1", 4) || getLE(in, 2) != 1) throw runtime_error("Неверный формат файла");
    h.year = getLE(in, 2); h.month = getLE(in, 1); h.count = getLE(in, 4);
    if (h.count > 100000 || h.year < 1900 || h.year > 9999 || h.month < 1 || h.month > 12 ||
        filesystem::file_size(path) != 13ULL + 333ULL * h.count) throw runtime_error("Неверный формат файла");
    remaining = h.count;
}
bool Reader::next(Clinic& c) {
    if (!remaining) return false;
    c = Clinic{}; c.id = getLE(in, 4);
    in.read(c.name, sizeof c.name); in.read(c.address, sizeof c.address);
    c.ownership = getLE(in, 1); c.doctors = getLE(in, 4); c.visits = getLE(in, 4);
    validate(c); --remaining; return true;
}
void syncReplace(const string& temp, const string& target) {
#ifdef _WIN32
    const auto from = filesystem::path(temp).wstring();
    const auto to = filesystem::path(target).wstring();
    HANDLE handle = CreateFileW(from.c_str(), GENERIC_WRITE, FILE_SHARE_READ, nullptr,
        OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL | FILE_FLAG_OPEN_REPARSE_POINT, nullptr);
    if (handle == INVALID_HANDLE_VALUE) throw runtime_error("Не удалось открыть временный файл");
    const BOOL flushed = FlushFileBuffers(handle);
    CloseHandle(handle);
    if (!flushed) throw runtime_error("Не удалось синхронизировать файл");
    if (!MoveFileExW(from.c_str(), to.c_str(), MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH))
        throw runtime_error("Не удалось сохранить файл. Данные не изменены");
#else
    int fd = open(temp.c_str(), O_RDONLY);
    if (fd < 0) throw runtime_error("Не удалось открыть временный файл");
    int rc = fsync(fd); close(fd);
    if (rc != 0) throw runtime_error("Не удалось синхронизировать файл");
    if (rename(temp.c_str(), target.c_str()) != 0) throw runtime_error("Не удалось сохранить файл. Данные не изменены");
    int dir = open(".", O_RDONLY | O_DIRECTORY);
    if (dir >= 0) { fsync(dir); close(dir); }
#endif
}
Writer::Writer(const string& path, Header header) : target(path), temp(path + ".tmp"), h(header) {
    if (filesystem::is_symlink(temp)) throw runtime_error("Недопустимый временный файл");
    out.open(temp, ios::binary | ios::trunc);
    if (!out) throw runtime_error("Не удалось создать временный файл");
    h.count = 0; writeHeader(out, h);
}
Writer::~Writer() { out.close(); if (!done) { error_code ec; filesystem::remove(temp, ec); } }
void Writer::add(const Clinic& c) {
    validate(c); if (h.count >= 100000) throw runtime_error("Слишком много записей");
    putLE(out, c.id, 4); out.write(c.name, sizeof c.name); out.write(c.address, sizeof c.address);
    putLE(out, c.ownership, 1); putLE(out, c.doctors, 4); putLE(out, c.visits, 4); ++h.count;
}
void Writer::commit() {
    out.seekp(0); writeHeader(out, h); out.flush(); if (!out) throw runtime_error("Ошибка записи");
    out.close(); if (!out) throw runtime_error("Ошибка закрытия файла");
    { Reader check(temp); Clinic c; while (check.next(c)) {} }
    syncReplace(temp, target); done = true;
}
string monthString(Header h) { ostringstream s; s << h.year << '-' << setw(2) << setfill('0') << int(h.month); return s.str(); }
