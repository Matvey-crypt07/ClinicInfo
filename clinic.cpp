#include "clinic.hpp"
#include "input.hpp"
#include <iostream>
#include <cstring>
#include <stdexcept>
using namespace std;
string trim(string s) {
    auto a = s.find_first_not_of(" \t\r\n");
    if (a == string::npos) return "";
    return s.substr(a, s.find_last_not_of(" \t\r\n") - a + 1);
}
void validate(const Clinic& c) {
    if (!c.id || c.id > 1000000000 || !memchr(c.name, 0, sizeof c.name) ||
        !memchr(c.address, 0, sizeof c.address) || trim(c.name).empty() || trim(c.address).empty() ||
        strpbrk(c.name, "\r\n\t|") || strpbrk(c.address, "\r\n\t|") ||
        (c.ownership != 1 && c.ownership != 2) || !c.doctors || c.doctors > 100000 || c.visits > 10000000)
        throw runtime_error("Неверный формат записи клиники");
}
void printHeader() { cout << "Название | Адрес | Форма | Врачи | Посещения\n"; }
void printClinic(const Clinic& c) {
    cout << c.name << " | " << c.address << " | "
         << (c.ownership == 1 ? "гос." : "частная") << " | " << c.doctors << " | " << c.visits << '\n';
}
Clinic readClinic() {
    Clinic c{}; c.id=1;

    strcpy(c.name, field("Название: ", 127).c_str());
    strcpy(c.address, field("Адрес: ", 191).c_str());
    c.ownership = number("Форма (1 – гос., 2 – частная): ", 1, 2);
    c.doctors = number("Врачи (1–100000): ", 1, 100000);
    c.visits = number("Посещения (0–10000000): ", 0, 10000000);
    validate(c);
    return c;
}
void editClinic(Clinic& c) {
    cout << "1 – название; 2 – адрес; 3 – форма; 4 – врачи; 5 – посещения\n";
    switch (number("Поле: ", 1, 5)) {
        case 1: memset(c.name, 0, sizeof c.name); strcpy(c.name, field("Новое название: ", 127).c_str()); break;
        case 2: memset(c.address, 0, sizeof c.address); strcpy(c.address, field("Новый адрес: ", 191).c_str()); break;
        case 3: c.ownership = number("Новая форма (1/2): ", 1, 2); break;
        case 4: c.doctors = number("Врачи: ", 1, 100000); break;
        case 5: c.visits = number("Посещения: ", 0, 10000000); break;
    }
    validate(c);
}
