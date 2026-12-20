#pragma once
#include <string>
#include <cstdint>
using namespace std;
struct Cancel {};
struct EndInput {};
string line(const string& prompt, bool cancel = true);
uint32_t number(const string& prompt, uint32_t lo, uint32_t hi);
string field(const string& prompt, size_t maxBytes);
bool confirm(const string& prompt);
string password(const string& prompt);
