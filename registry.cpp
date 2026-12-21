#include "registry.hpp"
#include <algorithm>
#include <vector>
#include <stdexcept>
using namespace std;

bool Query::matches(const Clinic& c) const {
    return (name.empty() || name == c.name) &&
           (!ownership || ownership == c.ownership) &&
           c.doctors >= minDoctors && c.visits >= minVisits;
}
static bool lessBy(const Clinic& a, const Clinic& b, int field) {
    switch (field) {
        case 1: return a.id < b.id;
        case 2: return string(a.name) < b.name;
        case 3: return string(a.address) < b.address;
        case 4: return a.ownership < b.ownership;
        case 5: return a.doctors < b.doctors;
        case 6: return a.visits < b.visits;
        default: throw runtime_error("Неизвестное поле сортировки");
    }
}
Header Registry::view(bool second, const Query& q,
                      const function<void(const Clinic&)>& output) const {
    Reader reader(second ? PRIVATE_FILE : MAIN_FILE);
    Clinic c;
    // Обычный поиск сразу передаёт совпадения на вывод.
    if (!q.sortBy) {
        while (reader.next(c)) if (q.matches(c)) output(c);
    } else {
        vector<Clinic> rows;
        while (reader.next(c)) if (q.matches(c)) rows.push_back(c);
        stable_sort(rows.begin(), rows.end(), [&](const Clinic& a, const Clinic& b) {
            return q.descending ? lessBy(b, a, q.sortBy) : lessBy(a, b, q.sortBy);
        });
        for (const auto& row : rows) output(row);
    }
    return reader.h;
}
Clinic Registry::byId(uint32_t id) const {
    Reader reader(MAIN_FILE);
    Clinic c;
    while (reader.next(c)) if (c.id == id) return c;
    throw runtime_error("Запись не найдена");
}
void Registry::append(const Clinic& item) const {
    validate(item);
    Reader reader(MAIN_FILE);
    Writer writer(MAIN_FILE, reader.h);
    Clinic c;
    while (reader.next(c)) {
        if (c.id == item.id) throw runtime_error("Номер записи уже занят");
        if (string(c.name)==item.name && string(c.address)==item.address)
            throw runtime_error("Эта клиника с таким адресом уже есть в журнале");
        writer.add(c);
    }
    writer.add(item);
    reader.close();
    writer.commit();
}
void Registry::replace(uint32_t id, const Clinic* replacement) const {
    if (replacement && replacement->id != id) throw runtime_error("Номер записи нельзя изменить");
    Reader reader(MAIN_FILE);
    Writer writer(MAIN_FILE, reader.h);
    Clinic c;
    bool found = false;
    while (reader.next(c)) {
        if (c.id != id) {
            if (replacement && string(c.name)==replacement->name && string(c.address)==replacement->address)
                throw runtime_error("Эта клиника с таким адресом уже есть в журнале");
            writer.add(c);
        }
        else {
            if (found) throw runtime_error("В файле повторяется номер записи");
            found = true;
            if (replacement) writer.add(*replacement);
        }
    }
    if (!found) throw runtime_error("Запись не найдена");
    reader.close();
    writer.commit();
}
uint32_t Registry::savePrivate() const {
    Reader reader(MAIN_FILE);
    Writer writer(PRIVATE_FILE, reader.h);
    Clinic c;
    uint32_t count = 0;
    while (reader.next(c)) {
        if (c.ownership == 2) {
            writer.add(c);
            ++count;
        }
    }
    reader.close();
    writer.commit();
    return count;
}
Totals Registry::totals() const {
    Reader reader(MAIN_FILE);
    Totals result;
    Clinic c;
    while (reader.next(c)) {
        result.doctors += c.doctors;
        result.visits += c.visits;
    }
    return result;
}
double Totals::average() const {
    if (!doctors) throw runtime_error("Нет данных для расчёта");
    return static_cast<double>(visits) / doctors;
}
