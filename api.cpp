// Узкая граница библиотеки. Входные и выходные строки используют UTF-8.
// Исключения C++ никогда не пересекают границу C ABI.
#include "registry.hpp"
#include "auth.hpp"
#include <sstream>
#include <charconv>
#include <cstring>
#include <iomanip>
#include <stdexcept>
using namespace std;

static uint32_t integer(const string& s, uint32_t lo, uint32_t hi, const string& title) {
    uint32_t value{};
    auto end = s.data() + s.size();
    auto result = from_chars(s.data(), end, value);
    if (result.ec != errc{} || result.ptr != end || value < lo || value > hi)
        throw runtime_error(title + " — целое число от " + to_string(lo) + " до " + to_string(hi));
    return value;
}
static void copyText(char* dst, size_t capacity, const string& raw, const string& title) {
    string s = trim(raw);
    if (s.empty() || s.size() >= capacity || s.find_first_of("\t\r\n|") != string::npos)
        throw runtime_error(title + " — от 1 до " + to_string(capacity-1) + " байт без табуляции и знака |");
    memcpy(dst, s.c_str(), s.size() + 1);
}
static Clinic fromForm(const char* const* fields) {
    Clinic c{};
    c.id = integer(fields[0], 1, 1000000000, "Номер записи");
    copyText(c.name, sizeof c.name, fields[1], "Название");
    copyText(c.address, sizeof c.address, fields[2], "Адрес");
    c.ownership = integer(fields[3], 1, 2, "Форма собственности");
    c.doctors = integer(fields[4], 1, 100000, "Врачи");
    c.visits = integer(fields[5], 0, 10000000, "Посещения");
    validate(c);
    return c;
}
static string dispatch(string cmd, int argc, const char* const* args) {
    static bool loggedIn = false;
    static bool started = false;
    auto require = [&](int n) {
        if (argc != n) throw runtime_error("Неверное число параметров");
    };
    if (cmd == "start") {
        startSession();
        started = true;
        loggedIn = false;
        return filesystem::exists("auth.dat") ? "login" : "setup";
    }
    if (!started) throw runtime_error("Сначала откройте приложение");
    if (cmd == "setup") {
        require(2);
        registerUser(args[0], args[1]);
        loggedIn = true;
        return "";
    }
    if (cmd == "reset_password") {
        require(2);
        loggedIn = false;
        resetPassword(args[0], args[1]);
        loggedIn = true;
        return "";
    }
    if (cmd == "login") {
        require(1);
        loggedIn = checkPassword(args[0]);
        if (!loggedIn) throw runtime_error("Неверный пароль");
        return "";
    }
    if (cmd == "lock") { loggedIn = false; return ""; }
    if (cmd == "close") { loggedIn = false; started = false; stopSession(); return ""; }
    if (!loggedIn) throw runtime_error("Сначала войдите в программу");
    Registry reg;
    if (cmd == "new" || cmd == "demo") {
        require(2);
        if (filesystem::exists(MAIN_FILE) && string(args[1]) != "yes")
            throw runtime_error("Подтвердите замену журнала");
        string ym = args[0];
        if (ym.size() != 7 || ym[4] != '-') throw runtime_error("Формат месяца ГГГГ-ММ");
        Header h{uint16_t(integer(ym.substr(0,4), 1900, 9999, "Год")),
                 uint8_t(integer(ym.substr(5), 1, 12, "Месяц")), 0};
        Writer w(MAIN_FILE, h);
        if (cmd == "demo") {
            w.add(Clinic{1,"Альфа","ул. Учебная, 1",2,10,300});
            w.add(Clinic{2,"Бета","ул. Учебная, 2",1,15,450});
            w.add(Clinic{3,"Гамма","ул. Учебная, 3",2,5,150});
        }
        w.commit();
    } else if (cmd == "suggest") {
        require(2);
        // Для подсказки ID и проверки адреса достаточно одного прохода.
        uint32_t largest = 0;
        bool duplicate = false;
        Header h = reg.view(false, Query{}, [&](const Clinic& c) {
            if (c.id > largest) largest = c.id;
            if (string(args[0]) == c.name && string(args[1]) == c.address) duplicate = true;
        });
        if (duplicate) throw runtime_error("Эта клиника с таким адресом уже есть в журнале");
        return monthString(h) + "\t" + (largest < 1000000000 ? to_string(largest+1) : "");
    } else if (cmd == "add" || cmd == "edit") {
        require(6);
        Clinic c = fromForm(args);
        if (cmd == "add") reg.append(c);
        else reg.replace(c.id, &c);
    } else if (cmd == "delete") {
        require(1);
        reg.replace(integer(args[0], 1, 1000000000, "Номер записи"), nullptr);
    } else if (cmd == "private") {
        return to_string(reg.savePrivate());
    } else if (cmd == "stats") {
        Totals t = reg.totals();
        ostringstream out;
        out << t.doctors << '\t' << t.visits << '\t' << fixed << setprecision(2) << t.average();
        return out.str();
    } else if (cmd == "view") {
        require(7);
        Query q;
        bool second = integer(args[0], 0, 1, "Файл");
        q.name = trim(args[1]);
        q.ownership = integer(args[2], 0, 2, "Форма собственности");
        q.minDoctors = integer(args[3], 0, 100000, "Врачи");
        q.minVisits = integer(args[4], 0, 10000000, "Посещения");
        q.sortBy = integer(args[5], 0, 6, "Поле сортировки");
        q.descending = integer(args[6], 0, 1, "Направление");
        ostringstream rows;
        Header h = reg.view(second, q, [&](const Clinic& c) {
            rows << c.id << '\t' << c.name << '\t' << c.address << '\t'
                 << int(c.ownership) << '\t' << c.doctors << '\t' << c.visits << '\n';
        });
        return monthString(h) + "\t" + to_string(h.count) + "\n" + rows.str();
    } else throw runtime_error("Неизвестная команда");
    return "";
}
#ifdef _WIN32
#define CLINIC_EXPORT __declspec(dllexport)
#else
#define CLINIC_EXPORT
#endif
extern "C" CLINIC_EXPORT const char* clinic_call(const char* cmd, int argc, const char* const* args) noexcept {
    static thread_local string answer;
    try {
        answer = "+" + dispatch(cmd, argc, args);
    } catch (const exception& e) { answer = string("-") + e.what(); }
      catch (...) { answer = "-Не удалось выполнить команду"; }
    return answer.c_str();
}
