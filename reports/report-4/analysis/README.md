# Analiza eksperymentów Raportu 4

## Walidacja i agregacja PB1/PB2

Z katalogu głównego repozytorium uruchom:

```sh
uv run --no-project --offline --python /usr/bin/python3 \
  reports/report-4/analysis/analyze_results.py
```

Skrypt używa wyłącznie standardowej biblioteki Pythona. Nie instaluje
pakietów i nie wymaga budowania projektu Rust. Wczytuje sześć ukończonych
kampanii `rq1` i `rq2` z `project/results/`, zapisanych w commicie `02df6d4`.
Nie modyfikuje surowych danych.

Przed zapisem wyników sprawdza scenariusze, metadane, kompletność powtórzeń,
jednostki, identyfikatory wariantów i flagi powodzenia. Porównuje też listy
problemów między pomiarami oraz z 30 wspólnymi scenariuszami Raportu 3.
To kontrola metadanych zadań, nie niezależne porównanie definicji grafów.
Poprawność obliczanych odległości sprawdzają testy `graph-core`.

Dla czasu oblicza medianę pięciu powtórzeń tej samej instancji, a następnie
medianę 200 takich wyników. Dla liczników i pamięci używa jednego pomiaru
na instancję. Ilorazy wariantów oblicza dla sparowanych instancji. Raportuje
ich medianę, kwartyle i liczbę wygranych, remisów oraz przegranych.
Kolumny `numerator_wins`, `ties` i `denominator_wins` odnoszą się do mniejszej
wartości licznika. Pamięć obejmuje śledzoną alokację pomocniczą wraz z wynikiem,
lecz nie obejmuje wejściowej reprezentacji grafu.

Wyniki trafiają do `reports/report-4/data/rq/`:

- `aggregates.csv`: mediany, minima i maksima po instancjach,
- `paired-comparisons.csv`: sparowane porównania czasu i pamięci,
- `rq1-iteration-outcomes.csv`: zmiany liczby iteracji dla każdej kolejności
  względem `RQ1-BF-SRC`,
- `validation.json`: wyniki kontroli, opis metody, środowisko Pythona
  i sumy SHA-256 surowych CSV oraz źródeł analizy.

Plik `experiment_campaigns.py` czyta i sprawdza dane. `analyze_results.py`
wykonuje agregację, porównania i eksport. To rozdzielenie ma ułatwić
ponowne użycie sprawdzonego wejścia przy rysowaniu wykresów, bez ponownego
łączenia walidacji z kodem graficznym. Skrypt nie wykonuje pomiarów,
nie buduje raportu ani nie uruchamia testów projektu.

Obecna wersja zapisuje 2170 agregatów i 380 porównań sparowanych.
Dla czasu PB1 porównuje każdą z ośmiu pozostałych kolejności łuków
z kolejnością `SRC` na tych samych 200 instancjach w każdym scenariuszu.
Porównanie pamięci `SRC/BFS` pozostaje bez zmian. Czas przygotowania
kolejności, w tym przejścia BFS i sortowania, nie należy do zmierzonego
czasu Bellmana-Forda.

Można wskazać inne położenie repozytorium lub katalogu wyników:

```sh
uv run --no-project --offline --python /usr/bin/python3 \
  reports/report-4/analysis/analyze_results.py \
  --repository /ścieżka/do/repozytorium \
  --output /ścieżka/do/wyników-pochodnych
```

## Rysunek przykładowego grafu

Istniejący `plot_example_graph.py` rysuje wcześniej wyeksportowany graf
z `data/example-graph/`. Eksport powstaje z programu `demo` dla tej samej
instancji i czterech skal heurystyki H000, H025, H050 oraz H100. Do rysunków
potrzebny jest istniejący Matplotlib w wybranym interpreterze Pythona:

```sh
uv run --no-project --offline --python /usr/bin/python3 \
  reports/report-4/analysis/plot_example_graph.py
```

Wyniki to `reports/report-4/figures/example-graph.pdf` dla H000/H025
oraz `reports/report-4/figures/example-graph-h050-h100.pdf` dla H050/H100.
Obie ilustracje pokazują tę samą instancję wybraną dla czytelności,
a nie reprezentatywną próbkę.
Analiza PB1/PB2 nie używa Matplotliba.

## Wykresy wyników

Po wykonaniu analizy odtwórz cztery wykresy wektorowe:

```sh
uv run --no-project --offline --python /usr/bin/python3 \
  reports/report-4/analysis/plot_results.py
```

Wymagany jest Matplotlib dostępny w wybranym interpreterze. Skrypt zapisuje
pliki PDF w `reports/report-4/figures/`:

- `results-rq1-arc-order.pdf`: liczba iteracji i mediana sparowanych
  ilorazów czasu dla ośmiu kolejności łuków oraz wariantu kontrolnego LST
  na liście sąsiedztwa, przy 500 wierzchołkach,
- `results-rq2-time-ratio.pdf`: mediana sparowanych ilorazów czasu
  wielokrotnej Dijkstry i Floyda-Warshalla dla pięciu rozmiarów
  i jedenastu gęstości,
- `results-rq2-selected-times.pdf`: mediany bezwzględnych czasów obu
  algorytmów przy 100 i 500 wierzchołkach,
- `results-representation-map.pdf`: mapa pięciu par macierz/lista
  z osobnej kampanii Raportu 3, przy pięciu rozmiarach i sześciu
  gęstościach.

Mapa przedstawia **iloraz dwóch median** czasu, macierz/lista, dla kohorty
`all` z `reports/report-3/data/aggregates.csv`. To inna statystyka
niż **mediana 200 ilorazów sparowanych** użyta dla PB1 i PB2. Kolor
na mapie ma wspólną skalę logarytmiczną dla pięciu par, nasyconą
przy czterokrotnej przewadze. Tekst w komórce podaje rzeczywisty iloraz
zaokrąglony tylko do prezentacji. Wykresy nie łączą w ranking algorytmów
rozwiązujących różne zadania SPSP, SSSP i APSP.

Opcjonalny podgląd PNG można zapisać poza repozytorium:

```sh
uv run --no-project --offline --python /usr/bin/python3 \
  reports/report-4/analysis/plot_results.py \
  --previews /tmp/opencode/report4-figures
```

Pozostałe wykresy czasu, pamięci i wpływu heurystyki z Raportu 3
znajdują się w `reports/report-3/figures/`. Dwie dwupanelowe ilustracje
tego samego grafu i pary S–T pokazują kolejno H000/H025 oraz H050/H100.
