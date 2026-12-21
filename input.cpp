#include "input.hpp"
#include "clinic.hpp"
#include <iostream>
#include <stdexcept>
#ifdef _WIN32
#include <windows.h>
#else
#include <termios.h>
#include <unistd.h>
#endif
using namespace std;
string line(const string& prompt, bool cancel) {
    cout << prompt << flush;
    string s;
    if (!getline(cin, s)) throw EndInput{};
    if (cancel && (s == "/отмена" || s == "/cancel")) throw Cancel{};
    return s;
}
uint32_t number(const string& prompt, uint32_t lo, uint32_t hi) {
    while (true) {
        string s = trim(line(prompt));
        try {
            if (s.empty() || s.find_first_not_of("0123456789") != string::npos)
                throw invalid_argument("number");
            unsigned long long n = stoull(s);
            if (n >= lo && n <= hi) return static_cast<uint32_t>(n);
        } catch (const exception&) {}
        cout << "Неверное значение. Допустимо: " << lo << "–" << hi << ". Повторите ввод.\n";
    }
}
string field(const string& prompt, size_t maxBytes) {
    while (true) {
        string s = trim(line(prompt));
        if (!s.empty() && s.size() <= maxBytes && s.find_first_of("\r\n\t|") == string::npos && s.find('\0') == string::npos) return s;
        cout << "Неверная строка (1–" << maxBytes << " байт). Повторите ввод.\n";
    }
}
bool confirm(const string& prompt) {
    while (true) {
        string s = trim(line(prompt + " (д/н): "));
        if (s == "д" || s == "Д" || s == "y") return true;
        if (s == "н" || s == "Н" || s == "n") return false;
        cout << "Введите д или н.\n";
    }
}
string password(const string& prompt) {
#ifdef _WIN32
    HANDLE input = GetStdHandle(STD_INPUT_HANDLE);
    DWORD old = 0;
    bool changed = GetConsoleMode(input, &old) && SetConsoleMode(input, old & ~ENABLE_ECHO_INPUT);
    auto restore = [&] { if (changed) SetConsoleMode(input, old); };
#else
    termios old{}, hidden{};
    bool changed = isatty(STDIN_FILENO) && tcgetattr(STDIN_FILENO, &old) == 0;
    if (changed) { hidden = old; hidden.c_lflag &= ~ECHO; changed = tcsetattr(STDIN_FILENO, TCSAFLUSH, &hidden) == 0; }
    auto restore = [&] { if (changed) tcsetattr(STDIN_FILENO, TCSANOW, &old); };
#endif
    try {
        string s = line(prompt, false);
        if (changed) { restore(); cout << '\n'; }
        return s;
    } catch (...) {
        restore();
        throw;
    }
}
