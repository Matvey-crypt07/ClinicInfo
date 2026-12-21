#pragma once
#include <string>
#include <cstdint>
#include <cstddef>
struct Cancel {};
struct EndInput {};
std::string line(const std::string& prompt, bool cancel = true);
uint32_t number(const std::string& prompt, uint32_t lo, uint32_t hi);
std::string field(const std::string& prompt, std::size_t maxBytes);
bool confirm(const std::string& prompt);
std::string password(const std::string& prompt);
