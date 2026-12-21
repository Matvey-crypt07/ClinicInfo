#include "registry.hpp"
#include "operations.hpp"
#include "storage.hpp"
#include "input.hpp"
#include <iostream>
#include <iomanip>
#include <vector>
#include <algorithm>
#include <set>
#include <stdexcept>
using namespace std;
static Header readMonth() {
    while (true) {
        string s = trim(line("Отчётный месяц (ГГГГ-ММ): "));
        if (s.size() == 7 && s[4] == '-' && s.substr(0,4).find_first_not_of("0123456789") == string::npos && s.substr(5).find_first_not_of("0123456789") == string::npos) {
            int y = stoi(s.substr(0,4)), m = stoi(s.substr(5));
            if (y >= 1900 && m >= 1 && m <= 12) return Header{static_cast<uint16_t>(y), static_cast<uint8_t>(m), 0};
        }
        cout << "Неверный месяц. Повторите ввод.\n";
    }
}
void createFile() {
    if (filesystem::exists(MAIN_FILE) && !confirm("Заменить исходный файл?")) throw Cancel{};
    Header h = readMonth(); uint32_t n = number("Число записей (0–100000): ", 0, 100000);
    Writer w(MAIN_FILE, h); set<pair<string,string>> keys;
    for (uint32_t i = 0; i < n;) {
        Clinic c = readClinic();
        c.id=i+1;
        if (!keys.emplace(c.name,c.address).second) { cout << "Филиал уже есть. Повторите запись.\n"; continue; }
        w.add(c); ++i;
    }
    w.commit(); cout << "Файл clinics.dat создан. Записей: " << n << '\n';
}
void showFile(bool second) {
    Reader r(second ? PRIVATE_FILE : MAIN_FILE);
    cout << "Отчётный месяц: " << monthString(r.h) << '\n';
    if (!r.h.count) { cout << "Список клиник пуст\n"; return; }
    printHeader(); Clinic c; while (r.next(c)) printClinic(c);
}
void addClinic() {
    Reader rd(MAIN_FILE);
    Clinic t; uint32_t key=0;
    while (rd.next(t)) key=max(key,t.id);
    rd.close();
    Clinic c=readClinic();
    c.id=key+1;
    Registry{}.append(c);
    cout << "Запись добавлена\n";
}
void changeClinic(bool remove) {
    Reader rd(MAIN_FILE);
    if (!rd.h.count) { cout<<"Список клиник пуст\n"; return; }
    Clinic c; uint32_t i=0;
    while (rd.next(c)) { cout << ++i << ". "; printClinic(c); }
    auto row=number("Номер строки: ",1,i);
    Reader chosen(MAIN_FILE);
    while(row--) if (!chosen.next(c)) throw runtime_error("Запись не найдена");
    auto id=c.id;
    rd.close();
    chosen.close();
    Registry reg;
    printHeader();
    printClinic(c);
    if (!remove) editClinic(c);
    if (!confirm(remove ? "Подтвердить удаление?" : "Подтвердить изменение?")) throw Cancel{};
    reg.replace(id, remove ? nullptr : &c);
    cout << (remove ? "Запись удалена\n" : "Запись изменена\n");
}
static void display(const Query& q, const string& empty) {
    bool found = false;
    Registry{}.view(false, q, [&](const Clinic& c) {
        if (!found) printHeader();
        found = true; printClinic(c);
    });
    if (!found) cout << empty << '\n';
}
void searchClinic() {
    Query q;
    q.name = field("Введите полное название клиники: ", 127);
    display(q, "Клиники с указанным названием не найдены");
}
void sortClinics() {
    Query q;
    cout << "1 – порядок добавления; 2 – название; 3 – адрес; 4 – форма; 5 – врачи; 6 – посещения\n";
    q.sortBy = number("Поле: ", 1, 6);
    q.descending = number("1 – возрастание, 2 – убывание: ", 1, 2) == 2;
    display(q, "Список клиник пуст");
}
void filterClinics() {
    Query q;
    auto f = number("1 – форма, 2 – минимум врачей, 3 – минимум посещений: ", 1, 3);
    if (f == 1) q.ownership = number("Форма (1/2): ", 1, 2);
    if (f == 2) q.minDoctors = number("Минимум: ", 0, 100000);
    if (f == 3) q.minVisits = number("Минимум: ", 0, 10000000);
    display(q, "Записи по заданному условию не найдены");
}
void exportPrivate() {
    auto n = Registry{}.savePrivate();
    cout << "Файл private_clinics.dat сформирован. Записей: " << n << '\n';
}
void workload() {
    auto t = Registry{}.totals();
    if (!t.doctors) { cout << "Нет данных для расчёта\n"; return; }
    cout << "Всего врачей: " << t.doctors << "\nВсего посещений: " << t.visits << '\n';
    cout << "Средняя нагрузка: " << fixed << setprecision(2) << t.average() << " посещения/врач\n";
}
