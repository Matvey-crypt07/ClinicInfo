#pragma once
#include "clinic.hpp"
#include <fstream>
#include <filesystem>
using namespace std;
inline const string MAIN_FILE = "clinics.dat", PRIVATE_FILE = "private_clinics.dat";
struct Header { uint16_t year; uint8_t month; uint32_t count; };
void putLE(ostream& out, uint32_t v, int bytes);
uint32_t getLE(istream& in, int bytes);
void syncReplace(const string& temp, const string& target);
class Reader {
    ifstream in;
    uint32_t remaining;
public:
    Header h;
    explicit Reader(const string& path);
    bool next(Clinic& c);
    void close() { in.close(); }
};
class Writer {
    string target, temp;
    ofstream out;
    Header h;
    bool done = false;
public:
    Writer(const string& path, Header header);
    ~Writer();
    void add(const Clinic& c);
    void commit();
};
string monthString(Header h);
