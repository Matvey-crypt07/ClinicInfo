#pragma once
#include <cstdint>
#include <string>
using namespace std;
struct Clinic {
    uint32_t id{};
    char name[128]{};
    char address[192]{};
    uint8_t ownership{};
    uint32_t doctors{}, visits{};
};
string trim(string s);
void validate(const Clinic& c);
void printClinic(const Clinic& c);
void printHeader();
Clinic readClinic();
void editClinic(Clinic& c);
