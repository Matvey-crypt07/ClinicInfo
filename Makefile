CXX ?= g++
CXXFLAGS ?= -std=c++17 -Wall -Wextra -Wpedantic -O2
PYTHON ?= /usr/bin/python3
LDLIBS = -lcrypto -ldl
CORE = clinic.cpp input.cpp storage.cpp operations.cpp auth.cpp registry.cpp system_auth.cpp
HEADERS = clinic.hpp input.hpp storage.hpp operations.hpp auth.hpp registry.hpp system_auth.hpp
.PHONY: all run check clean
all: clinicinfo libclinic.so
clinicinfo: main.cpp $(CORE) $(HEADERS)
	$(CXX) $(CXXFLAGS) main.cpp $(CORE) -o $@ $(LDLIBS)
libclinic.so: api.cpp $(CORE) $(HEADERS)
	$(CXX) $(CXXFLAGS) -fPIC -shared api.cpp $(CORE) -o $@ $(LDLIBS)
run: all
	$(PYTHON) -B app.py
check: all
	$(PYTHON) -B tests.py
clean:
	rm -f clinicinfo libclinic.so
