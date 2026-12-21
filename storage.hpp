#pragma once
#include "clinic.hpp"
#include <fstream>
#include <filesystem>
inline const std::string MAIN_FILE = "clinics.dat", PRIVATE_FILE = "private_clinics.dat";
struct Header { uint16_t year; uint8_t month; uint32_t count; };
void putLE(std::ostream& out, uint32_t v, int bytes);
uint32_t getLE(std::istream& in, int bytes);
void syncReplace(const std::string& temp, const std::string& target);
class Reader {
    std::ifstream in;
    uint32_t remaining;
public:
    Header h;
    explicit Reader(const std::string& path);
    bool next(Clinic& c);
    void close() { in.close(); }
};
class Writer {
    std::string target, temp;
    std::ofstream out;
    Header h;
    bool done = false;
public:
    Writer(const std::string& path, Header header);
    ~Writer();
    void add(const Clinic& c);
    void commit();
};
std::string monthString(Header h);
