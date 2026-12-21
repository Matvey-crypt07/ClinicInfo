@echo off
setlocal
set PYTHONUTF8=1
cd /d "%~dp0"
where cl >nul 2>nul
if errorlevel 1 (
  echo Open "x64 Native Tools Command Prompt for VS 2022" and run this script.
  exit /b 1
)
where py >nul 2>nul
if errorlevel 1 (
  echo Install Python 3.12 x64 for Windows, including the Python launcher.
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" py -3.12 -m venv .venv
if errorlevel 1 exit /b 1
set "PY=.venv\Scripts\python.exe"
"%PY%" -m pip install PyQt5 pyinstaller
if errorlevel 1 exit /b 1
"%PY%" -c "import struct; assert struct.calcsize('P') == 8"
if errorlevel 1 exit /b 1
set "CORE=clinic.cpp input.cpp storage.cpp operations.cpp auth.cpp registry.cpp"
set "FLAGS=/nologo /std:c++17 /EHsc /utf-8 /O2 /MT /D_WIN32_WINNT=0x0A00 /DNOMINMAX"
cl %FLAGS% /LD api.cpp %CORE% /link /OUT:clinic.dll bcrypt.lib advapi32.lib
if errorlevel 1 exit /b 1
cl %FLAGS% main.cpp %CORE% /link /OUT:clinicinfo.exe bcrypt.lib advapi32.lib
if errorlevel 1 exit /b 1
"%PY%" -B tests.py
if errorlevel 1 exit /b 1
set QT_QPA_PLATFORM=offscreen
"%PY%" -B app.py --check
if errorlevel 1 exit /b 1
set QT_QPA_PLATFORM=
"%PY%" -m PyInstaller --clean -y --noupx --onedir --windowed --name ClinicInfo --add-binary "clinic.dll;." --add-data "chevron.svg;." --add-data "catalog.json;." --add-data "doctors.json;." app.py
if errorlevel 1 exit /b 1
echo Build: dist\ClinicInfo\ClinicInfo.exe
