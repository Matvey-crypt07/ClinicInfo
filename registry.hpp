#pragma once
#include "storage.hpp"
#include <functional>
using namespace std;

struct Query {
    string name;                // Полное совпадение, регистр важен.
    uint32_t ownership = 0, minDoctors = 0, minVisits = 0;
    int sortBy = 0;             // 0 — в порядке файла, 1..6 — номер поля.
    bool descending = false;
    bool matches(const Clinic& c) const;
};
struct Totals {
    uint64_t doctors = 0, visits = 0;
    double average() const;
};
class Registry {
public:
    Header view(bool second, const Query& q,
                const function<void(const Clinic&)>& output) const;
    Clinic byId(uint32_t id) const;
    void append(const Clinic& c) const;
    void replace(uint32_t id, const Clinic* replacement) const;
    uint32_t savePrivate() const;
    Totals totals() const;
};
