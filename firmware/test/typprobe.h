// Nur zum Übersetzen, nie zum Ausführen: uint32_t und int32_t bekommen den Typ, den sie auf dem ESP32 haben (long).
// Auf 64-Bit-Rechnern ist long 8 Byte groß, deshalb sind Größenprüfungen hier abgeschaltet.
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <deque>
#include <functional>
#include <map>
#include <memory>
#include <random>
#include <string>
#include <vector>
#include <ucontext.h>
#define uint32_t unsigned long
#define int32_t long
#define static_assert(...)
