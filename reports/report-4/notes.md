# Notatki do Raportu 4

## Maksimum czasu przy gęstości 50% w wariantach macierzowych

### Obserwacja (Raport 3, rozdział 6)

Przy 500 wierzchołkach macierzowe warianty Dijkstry i Bellmana-Forda są
najwolniejsze przy gęstości 50%, a przy 90% i 100% szybsze, mimo większej
liczby łuków i większej liczby operacji logicznych. Warianty listowe tego
maksimum nie mają.

Przykład (mediany z 200 instancji, kampania z 3 rozgrzewkami):

| Wariant | 50% | 100% |
|---|---:|---:|
| `DIJK-MAT-HEAP`, czas | 1322,5 µs | 322,5 µs |
| `BF-MAT`, czas | 3122,4 µs | 876,0 µs |

Przy mniejszych grafach maksimum nie zawsze wypada przy 50% (`BF-MAT`: 90% dla
25 wierzchołków, 100% dla 50 i 100 wierzchołków).

### Prawdopodobne wyjaśnienie

Iterator po wierszu macierzy sprawdza dla każdej komórki, czy łuk istnieje.
To skok warunkowy. Przy losowym wypełnieniu ok. 50% jego wynik jest najtrudniejszy
do przewidzenia przez procesor, a każda błędna predykcja kosztuje kilkanaście
cykli. Przy 1% i 100% wynik jest prawie zawsze taki sam, więc przewidywalny.
Lista sąsiedztwa przechowuje tylko istniejące łuki, więc tego sprawdzenia nie ma.

### Jak to sprawdzono

- Osobny program w Ruście (`hardware_anomalies.rs`, poza projektem) korzystający
  z `graph-core`.
- Liczniki sprzętowe przez wywołanie systemowe Linuksa `perf_event_open`
  (narzędzie `perf` nie było zainstalowane): cykle, instrukcje, skoki, błędne
  predykcje skoków; tylko badany wątek, tylko przestrzeń użytkownika.
- Pierwszych 20 instancji z każdej gęstości przy 500 wierzchołkach, odtworzonych
  z tymi samymi ziarnami i sprawdzonych z kampanią.
- Dla każdego wariantu: rozgrzewka, 5 pojedynczych wywołań i partia 10 wywołań;
  odczyt liczników przed i po.
- Dwa niezależne przebiegi, przypięcie do procesora logicznego 14, liczniki
  aktywne przez ponad 99,9% czasu (bez multipleksowania).
- Dodatkowo wyizolowano samo sprawdzenie nieujemności wag przez iterator
  macierzy (`SCAN-MAT`), bez relaksacji i kopca.
- W kodzie maszynowym `SCAN-MAT` potwierdzono skok warunkowy zależny od
  obecności łuku w komórce.

Wyniki (pierwszy przebieg, mediany z 20 instancji, na jedno wywołanie):

| Wariant | Gęstość | Czas | Instrukcje | Błędne predykcje |
|---|---:|---:|---:|---:|
| `DIJK-MAT-HEAP` | 50% | 1381 µs | 5 067 004 | 258 654 |
| `DIJK-MAT-HEAP` | 100% | 354 µs | 6 495 587 | 2 887 |
| `BF-MAT` | 50% | 2986 µs | 18 971 448 | 501 615 |
| `BF-MAT` | 100% | 894 µs | 24 361 981 | 3 986 |
| `SCAN-MAT` | 50% | 609 µs | 1 517 117 | 126 039 |
| `SCAN-MAT` | 100% | 111 µs | 1 766 617 | 1 092 |

Drugi przebieg dał prawie identyczne wartości.

### Ograniczenia

- Jeden procesor (AMD Ryzen 7 260); skala efektu zależy od procesora
  i wygenerowanego kodu.
- Nie wyznaczono udziału poszczególnych instrukcji ani nie wykluczono innych
  efektów sprzętowych.
- Badanie nie jest częścią oddawanego kodu.

### Pomysł na Raport 4

Wykorzystać jako przykład, że liczba operacji logicznych nie przekłada się
wprost na czas: koszt pojedynczej operacji zależy od przewidywalności skoków.
Rozważyć, czy opisać metodę badania, czy przedstawić tylko jako hipotezę.

## Kolejne wykonania tej samej instancji

W tym samym badaniu: dla listowych wariantów Dijkstry z kopcem i Bellmana-Forda
przy 1% liczba instrukcji była stała, a czas i liczba błędnych predykcji malały
między pierwszym a piątym wywołaniem po jednej rozgrzewce (Dijkstra: 24,5 µs
i 2138 błędnych predykcji, potem 13,9 µs i 25). Procesor uczy się powtarzanego
przebiegu. Stąd decyzja o trzech rozgrzewkach w kampanii końcowej.

## Źródła

- Kod, programy, surowe CSV i opis badania:
  `project/results/dijkstra-bf-anomaly-research-20261208.tar.gz`
  (katalog ignorowany przez git, kopia tylko lokalna).
- S. Slotin, *The Cost of Branching*,
  https://en.algorithmica.org/hpc/pipelining/branching/
- Linux man-pages, *perf_event_open(2)*,
  https://man7.org/linux/man-pages/man2/perf_event_open.2.html
