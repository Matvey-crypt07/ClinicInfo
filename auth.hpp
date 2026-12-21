#pragma once
#include <string>
bool authenticate();
void registerUser(const std::string& pass, const std::string& confirmation);
bool checkPassword(const std::string& pass);
void startSession();
void stopSession();
void resetPassword(const std::string& pass, const std::string& confirmation);
