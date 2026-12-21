#include "operations.hpp"
#include "auth.hpp"
#include "input.hpp"
#include <iostream>
#include <stdexcept>
#ifdef _WIN32
#include <windows.h>
#endif
using namespace std;
static void menu() {
    cout << "\n================ АС «Клиники» ================\n"
         << "1. Создать файл              7. Сортировка\n"
         << "2. Просмотреть               8. Фильтрация\n"
         << "3. Добавить                  9. Сформировать второй файл\n"
         << "4. Изменить                 10. Просмотреть второй файл\n"
         << "5. Удалить                  11. Расчёт нагрузки\n"
         << "6. Поиск                     0. Выход\n"
         << "Для отмены ввода: /отмена\n";
}
int main() {
#ifdef _WIN32
    SetConsoleCP(CP_UTF8);
    SetConsoleOutputCP(CP_UTF8);
#endif
    cout << "АС «Клиники» — обработка сведений клиник\n";
    try {
        startSession();
        if (!authenticate()) return 0;
        while (true) {
            menu();
            try {
                string command = line("Выберите пункт меню: ");
                if (command == "0") { cout << "Работа программы завершена\n"; break; }
                if (command == "1") createFile();
                else if (command == "2") showFile();
                else if (command == "3") addClinic();
                else if (command == "4") changeClinic(false);
                else if (command == "5") changeClinic(true);
                else if (command == "6") searchClinic();
                else if (command == "7") sortClinics();
                else if (command == "8") filterClinics();
                else if (command == "9") exportPrivate();
                else if (command == "10") showFile(true);
                else if (command == "11") workload();
                else cout << "Неизвестная команда. Повторите ввод\n";
            } catch (const Cancel&) { cout << "Операция отменена. Данные не изменены\n"; }
              catch (const exception& e) { cout << "Ошибка: " << e.what() << '\n'; }
        }
    } catch (const EndInput&) { cout << "Ввод завершён.\n"; }
      catch (const Cancel&) { cout << "Вход отменён.\n"; }
      catch (const exception& e) { cerr << "Ошибка запуска: " << e.what() << '\n'; return 1; }
    return 0;
}
