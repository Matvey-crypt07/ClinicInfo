#!/bin/sh
set -eu
cd "$(dirname "$0")"
make libclinic.so
python3 -m PyInstaller --clean -y --noupx --onedir --name ClinicInfo \
 --add-binary "libclinic.so:." --add-data "chevron.svg:." --add-data "catalog.json:." --add-data "doctors.json:." app.py

