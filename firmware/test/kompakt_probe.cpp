// Erzeugt schwierige Messreihen, packt sie mit dem Code der Firmware und legt beides in eine Datei: je Fall "Anzahl | hinten | vorne | Länge | Stück"
#include "kompakt.h"
#include <cstdio>
#include <random>
#include <vector>
int main(int, char** v) {
  FILE* f = fopen(v[1], "wb"); std::mt19937 g(5); size_t roh = 0, pack = 0, groesstes = 0;
  for (int fall = 0; fall < 4000; fall++) {
    uint16_t n = fall < 520 ? fall % 512 + 1 : g() % 512 + 1; std::vector<uint16_t> x[2];
    for (int c = 0; c < 2; c++) {
      int art = g() % 7; double p = 16384 + (int)(g() % 9000), s = 0; std::normal_distribution<double> r(0, art == 1 ? 40 : 1);
      for (int i = 0; i < n; i++) {
        s += r(g) * 2; s *= .97; p += s; double w = p + r(g);
        if (art == 2) w = g() % 65536; else if (art == 3) w = 65535; else if (art == 4 && g() % 9 == 0) w = 65535; else if (art == 5 && g() % 60 == 0) p = g() % 65000; else if (art == 6) w = i % 2 ? 0 : 65534;
        x[c].push_back((uint16_t)(w < 0 ? 0 : w > 65535 ? 65534 : w));
      }
    }
    std::vector<uint8_t> d(4700); size_t l = kompakt::stueck(d.data(), d.size(), 123456u + fall, x[0].data(), x[1].data(), n); if (!l) return 1;
    uint32_t len = l; fwrite(&n, 2, 1, f); fwrite(x[0].data(), 2, n, f); fwrite(x[1].data(), 2, n, f); fwrite(&len, 4, 1, f); fwrite(d.data(), 1, l, f); roh += n * 4; pack += l; if (l > groesstes) groesstes = l;
  }
  // zu kleiner Platz: 0 statt Überlauf
  std::vector<uint16_t> z(512); for (auto& w : z) w = g(); uint8_t klein[300]; klein[299] = 77; if (kompakt::stueck(klein, 299, 0, z.data(), z.data(), 512) != 0 || klein[299] != 77) return 2;
  fclose(f); printf("roh %zu gepackt %zu groesstes Stueck %zu\n", roh, pack, groesstes); return groesstes > 4700 ? 3 : 0;
}
