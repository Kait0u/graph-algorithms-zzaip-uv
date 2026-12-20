# Zmiany w implementacji po Raporcie 3

Plik pośredni. Zbiera w jednym miejscu, co zmieniono w kodzie po Raporcie 3, dlaczego
i co z tego wynika dla pomiarów. Jest materiałem do rozdziałów o metodyce, eksperymentach
dla pytań badawczych i ograniczeniach Raportu 4, a nie gotowym tekstem raportu.

## 1. Zestawy eksperymentów

- **Co:** trzy programy pomiarowe (czas, liczniki logiczne, pamięć) wymagają teraz
  pierwszego argumentu z nazwą zestawu: `general`, `rq1` albo `rq2`. Bez argumentu
  albo z nieznaną nazwą program kończy się błędem i niczego nie mierzy.
- **Po co:** wyraźnie rozdzielić badania główne z Raportów 2 i 3 od eksperymentów
  dla pytań badawczych. Pomiar pamięci musi działać w osobnym procesie, więc programy
  zostały te same, a zestaw wybiera, jakie konfiguracje się mierzą.
- **Identyfikatory:** zestaw sam określa listę konfiguracji i prefiks nazw w wynikach.
  `general` bez prefiksu, `rq1` z prefiksem `RQ1-`, `rq2` z prefiksem `RQ2-`.
- **Katalogi wyników:** zaczynają się od nazwy zestawu, potem rodzaj pomiaru, np.
  `general_logic_plan_RRRRMMDD_GGMMSS`. Wyniki z Raportów 2 i 3 mają dawne nazwy bez
  prefiksu, więc analiza R4 musi obsłużyć oba układy.
- **Usunięto** puste crate'y `experiments-rq1` i `experiments-rq2`.
- **Plan pomiarowy:** 25, 50, 100, 250 i 500 wierzchołków, 200 grafów na konfigurację,
  te same ziarna i ten sam współczynnik wag we wszystkich zestawach. Zestawy `general`
  i `rq1` mają gęstości 1%, 5%, 20%, 50%, 90% i 100%, więc `rq1` działa na tych samych
  grafach co badania główne. Zestaw `rq2` ma jedenaście gęstości: te same sześć oraz
  30%, 40%, 60%, 70% i 80%, żeby dokładniej znaleźć próg gęstości dla PB2. Grafy dla
  wspólnych gęstości są takie same jak w pozostałych zestawach.
- **Pliki:** `suite.rs`, `runner.rs`, trzy `main.rs`, `algorithm_configurations.rs`.

## 2. Kolejność łuków w Bellmanie-Fordzie (PB1)

### Reprezentacja listy łuków

- **Co:** nowa reprezentacja grafu `ArcList`. Przechowuje łuki w jednym wektorze
  w podanej kolejności i zwraca je w niej. Powstaje jako kopia łuków z definicji grafu.
- **Po co:** w obecnych reprezentacjach łuki przeglądane są wierzchołek po wierzchołku,
  więc kolejność losowa albo według stopnia wierzchołka końcowego jest w nich
  niewyrażalna. Lista łuków pozwala ją zadać wprost.
- **Zmiana w istniejącym kodzie:** metoda przeglądająca wszystkie łuki grafu przeszła
  z samego grafu do reprezentacji (`GraphRepresentation::arcs`). Lista i macierz
  sąsiedztwa nadal przeglądają wierzchołek po wierzchołku, więc ich kolejność się nie
  zmieniła. Sprawdzono to porównaniem pełnych sekwencji łuków przed zmianą i po niej
  (4 446 000 łuków dla listy i macierzy, rozmiary 25, 100 i 500, cztery gęstości)
  i były identyczne.
- **Ograniczenie:** w `ArcList` pobranie łuków jednego wierzchołka albo sprawdzenie
  istnienia łuku przegląda całą listę. Reprezentacja służy więc tylko Bellmanowi-Fordowi.
- **Bellman-Ford** nie został zmieniony. Jest generyczny względem reprezentacji i dostaje
  po prostu graf z listą łuków.

### Osiem kolejności

Wszystkie zaczynają od łuków posortowanych po parze (początek, koniec). Dzięki temu wynik
nie zależy od kolejności, w jakiej łuki podał generator. Kolejności z kryterium liczbowym
używają sortowania stabilnego, więc remisy zostają ułożone po (początek, koniec).

| Identyfikator | Kolejność |
|---|---|
| `RQ1-BF-SRC` | według wierzchołka początkowego, potem końcowego |
| `RQ1-BF-REV` | odwrócona kolejność `SRC` |
| `RQ1-BF-RND` | przetasowana z ustalonym ziarnem |
| `RQ1-BF-SRCDEG-DESC` / `-ASC` | według stopnia wychodzącego wierzchołka początkowego łuku, malejąco i rosnąco |
| `RQ1-BF-DSTDEG-DESC` / `-ASC` | według stopnia wychodzącego wierzchołka końcowego łuku, malejąco i rosnąco |
| `RQ1-BF-BFS` | według odległości początku łuku od źródła zadania w liczbie łuków (BFS), rosnąco |

- Łuki wychodzące z wierzchołków nieosiągalnych od źródła są w kolejności BFS na końcu.
  Nie wpływa to na wynik, bo z wierzchołka bez znanej odległości nic się nie relaksuje.
- Ziarno kolejności losowej to ziarno problemów powiększone o numer instancji. Trzy
  programy pomiarowe budują więc dla instancji dokładnie tę samą listę.
- Listy budowane są dla każdej instancji przed pomiarem i poza nim, więc czas ich budowy
  i pamięć nie wchodzą do wyników. Algorytm tylko iteruje po gotowej sekwencji.

### Odniesienie do Raportu 3 i kolejność z generatora

- Zestaw `rq1` zawiera też `BF-LST` z badań głównych (w wynikach `RQ1-BF-LST`) jako
  odniesienie do R3 na tych samych grafach.
- Raport 1 mówi o „kolejności pierwotnej z generatora”, ale nie jest ona jednolita.
  Do 50% gęstości generator losuje łuki, więc ich kolejność jest losowa (sprawdzono
  na próbach: grafy poniżej 50% prawie nigdy nie są posortowane), a przy 90% i 100%
  łuki są posortowane. Dlatego kolejność wyjściową zdefiniowano wprost jako `SRC`.
- Liczniki logiczne `RQ1-BF-SRC` i `RQ1-BF-LST` są identyczne na wszystkich
  6000 sparowanych instancjach. `SRC` korzysta z listy łuków, a `LST`
  z listy sąsiedztwa. Kolejność łuków wewnątrz jednego wierzchołka
  może się różnić, lecz nie zmienia liczników relaksacji w tej próbie.
  Czas wykonania jest różny. Same pomiary nie rozstrzygają,
  jaki jest udział układu danych i innych cech wykonania.

## 3. Wszystkie pary najkrótszych ścieżek przez wielokrotną Dijkstrę (PB2)

- **Co:** `LinearDijkstraAPSP` i `HeapDijkstraAPSP` uruchamiają Dijkstrę z każdego
  wierzchołka i składają wynik w macierzach odległości i poprzedników, w tym samym
  formacie co Floyd-Warshall. W PB2 używana jest wersja z kopcem na liście sąsiedztwa.
- **Identyfikatory w wynikach:** `RQ2-APSPDIJK-LST-HEAP` i `RQ2-FW-MAT`.
- **Liczniki logiczne** sumują się po wszystkich źródłach, bo każde wywołanie dostaje tego
  samego obserwatora.
- **Układ kodu:** wspólna pętla po źródłach jest w prywatnej cesze, a obie wersje podają
  tylko wywołanie Dijkstry z jednego źródła. Istniejące implementacje Dijkstry nie zostały
  przez to przerobione.

### Sprawdzenie wag ujemnych

- Pojedyncza Dijkstra zaczyna od przejrzenia wszystkich łuków w poszukiwaniu wag ujemnych
  i w wersji z licznikami zalicza to jako operacje na strukturach i porównania.
- W APSP powtarzanie tego przy każdym z |V| źródeł zawyżałoby koszt, którego
  Floyd-Warshall nie ma. Dlatego APSP sprawdza wagi raz na początku, jako część wykonania
  algorytmu (z tym samym obserwatorem, więc czas i liczniki to zawierają). Przy wadze
  ujemnej zwraca ten sam błąd co pojedyncza Dijkstra.
- Do tego w Dijkstrze dodano wersje `run_unchecked` i `run_unchecked_with_metrics`,
  widoczne tylko wewnątrz crate'a, bo przy ujemnej wadze dają błędny wynik bez
  zgłoszenia błędu. Zwykłe `run` i `run_with_metrics` zachowują się jak dotąd.

## 4. Obserwator rozwiniętych wierzchołków i wizualizacja

- **Co:** metoda `on_vertex_expanded` w obserwatorze przyjmuje numer wierzchołka, a obserwator
  metryk może opcjonalnie zapamiętywać kolejność rozwinięć. Domyślnie tego nie robi,
  więc liczniki w pomiarach są bez zmian. Zmiana dotyczy tylko A*, bo tylko on zgłasza
  rozwijanie wierzchołków. Współrzędne wierzchołków dostały metody `x()` i `y()`.
- **Po co:** rysunek przykładowego grafu wymaga zaznaczenia, które wierzchołki A* rozwinął.
- **Program `demo`** generuje instancję o indeksie 182 z próby
  (25 wierzchołków, 5%, ziarno 42), uruchamia A* z kopcem
  z heurystyką H000, H025, H050 i H100 dla tej samej pary źródła i celu i zapisuje graf,
  ścieżkę i rozwinięte wierzchołki do plików CSV w `reports/report-4/data/example-graph/`.
- **Skrypt** `reports/report-4/analysis/plot_example_graph.py` rysuje z nich
  `reports/report-4/figures/example-graph.pdf` dla H000/H025 oraz
  `reports/report-4/figures/example-graph-h050-h100.pdf` dla H050/H100.
- **Wynik:** źródło 21, cel 4, odległość 63, ścieżka z 7 łuków. A* rozwija
  13 wierzchołków przy H000, 9 przy H025, 8 przy H050 i 7 przy H100.
  Przy H025 poza ścieżką rozwijane są 10 i 22, a przy H050 tylko 10.
- **Uwaga do tekstu raportu:** graf wybrano ze względu na czytelność, więc to ilustracja,
  a nie przykład reprezentatywny. Liczby rozwinięć dotyczą A* z kopcem, wersja liniowa
  przy remisach mogłaby rozwijać wierzchołki w innej kolejności.

## 5. Wpływ na wyniki z Raportów 2 i 3

- Zestaw `general` ma te same 27 konfiguracji, te same identyfikatory i ten sam plan, co
  wcześniej. Nowe konfiguracje dodano wyłącznie w zestawach `rq1` i `rq2`.
- Kolejność łuków w liście i macierzy sąsiedztwa, zachowanie zwykłej Dijkstry i liczniki
  A* są niezmienione, więc wyniki R3 nie wymagają ponownego liczenia.
- Zmienił się tylko układ nazw katalogów wyników (prefiks zestawu) i sposób uruchamiania
  programów (obowiązkowy argument).

## 6. Co zweryfikowano

- Sekwencje łuków listy i macierzy sąsiedztwa przed zmianą i po niej są identyczne.
- Każda z ośmiu kolejności jest permutacją łuków definicji, a Bellman-Ford daje w niej
  takie same odległości jak na liście sąsiedztwa.
- APSP przez Dijkstrę (obie wersje) daje takie same odległości jak Floyd-Warshall,
  a przy wadze ujemnej zgłasza błąd.
- Trzy programy pomiarowe uruchomiono krótko dla `rq1` i `rq2`: wszystkie konfiguracje dają
  wyniki bez błędów, a identyfikatory mają właściwe prefiksy.
- Przeprowadzono sześć pełnych kampanii dla `rq1` i `rq2`, po trzy rodzaje
  pomiaru na zestaw. Ich 532 000 rekordów nie zawiera błędów wykonania.
  Surowe CSV zapisano w commicie `02df6d4`. Wspólne 30 konfiguracji mają
  identyczne listy problemów w sześciu przebiegach i w kampanii R3.
  Zweryfikowana analiza i dane pochodne: `reports/report-4/analysis/`
  oraz `reports/report-4/data/rq/`. Uwagi interpretacyjne:
  `reports/report-4/analysis-review.md`.
