# Analiza eksperymentów Raportu 4

## Walidacja i agregacja PB1/PB2

Z katalogu głównego repozytorium uruchom:

```sh
uv run --no-project --offline --python /usr/bin/python3 \
  reports/report-4/analysis/analyze_results.py
```

Skrypt używa wyłącznie standardowej biblioteki Pythona. Nie instaluje
pakietów i nie wymaga budowania projektu Rust. Wczytuje sześć ukończonych
kampanii `rq1` i `rq2` z `project/results/`, wskazanych w `CAMPAIGNS`
w `experiment_campaigns.py`. Kampanie liczników i pamięci pochodzą z commitu
`02df6d4`. Kampanie czasu powtórzono w warunkach Raportu 3 (rdzeń 14, tryb
`performance`, trzy rozgrzewki na serię) skryptem
`project/scripts/run_pb_timing_campaigns.py` z commitu `15fc708`, a ich
proweniencję opisuje `project/results/pb_timing_campaign_20261221/manifest.json`.
Pierwsze kampanie czasu pozostają w `project/results/`, ale nie są analizowane.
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
- `paired-comparisons.csv`: sparowane porównania czasu i pamięci oraz, dla
  PB1, liczby przejść każdej kolejności względem `RQ1-BF-SRC`,
- `rq1-iteration-outcomes.csv`: zmiany liczby iteracji dla każdej kolejności
  względem `RQ1-BF-SRC`,
- `validation.json`: wyniki kontroli, opis metody, środowisko Pythona
  i sumy SHA-256 surowych CSV oraz źródeł analizy.

Plik `experiment_campaigns.py` czyta i sprawdza dane. `analyze_results.py`
wykonuje agregację, porównania i eksport. To rozdzielenie ma ułatwić
ponowne użycie sprawdzonego wejścia przy rysowaniu wykresów, bez ponownego
łączenia walidacji z kodem graficznym. Skrypt nie wykonuje pomiarów,
nie buduje raportu ani nie uruchamia testów projektu.

Obecna wersja zapisuje 2170 agregatów i 620 porównań sparowanych.
Dla czasu PB1 porównuje każdą z ośmiu pozostałych kolejności łuków
z kolejnością `SRC` na tych samych 200 instancjach w każdym scenariuszu.
Liczbę przejść porównuje tak samo, jako iloraz wariant/`SRC` na tych samych
instancjach. Liczba przejść wynosi co najmniej 1, więc iloraz jest zawsze
określony. Porównanie pamięci `SRC/BFS` pozostaje bez zmian. Czas przygotowania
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

Po wykonaniu analizy odtwórz piętnaście wykresów wektorowych:

```sh
uv run --no-project --offline --python /usr/bin/python3 \
  reports/report-4/analysis/plot_results.py
```

Wymagany jest Matplotlib dostępny w wybranym interpreterze. Skrypt zapisuje
pliki PDF w `reports/report-4/figures/`:

- `results-rq1-iterations.pdf`, `results-rq1-iteration-balance.pdf`,
  `results-rq1-time-ratio.pdf` i `results-rq1-update-ratio.pdf`: cztery
  rysunki PB1 dla wszystkich 30 konfiguracji, z panelem na każdy rozmiar
  grafu. Pokazują kolejno medianę liczby przejść, liczbę grafów z mniejszą
  i większą liczbą przejść niż SRC (z `rq1-iteration-outcomes.csv`),
  medianę sparowanych ilorazów czasu wariant/SRC oraz iloraz median liczby
  aktualizacji odległości wariant/SRC. LST, który ma te same liczniki co
  SRC, pominięto na rysunkach bilansu i aktualizacji,
- `results-rq2-time-ratio.pdf`: mediana sparowanych ilorazów czasu
  wielokrotnej Dijkstry i Floyda-Warshalla dla pięciu rozmiarów
  i jedenastu gęstości,
- `results-rq2-advantage-map.pdf`: mapa 55 konfiguracji PB2 z medianą
  sparowanego ilorazu czasu Dijkstra/Floyd-Warshall i liczbą grafów,
  na których szybsza była Dijkstra. Obwódka oznacza konfiguracje,
  w których Dijkstra była szybsza na 51–149 z 200 grafów, co jest
  równoważne temu, że kwartyle ilorazu obejmują 1,
- `results-rq2-selected-times.pdf`: mediany bezwzględnych czasów obu
  algorytmów przy 100 i 500 wierzchołkach,
- `results-representation-map.pdf`: mapa pięciu par macierz/lista
  z osobnej kampanii Raportu 3, przy pięciu rozmiarach i sześciu
  gęstościach,
- `results-summary-{sssp,spsp,apsp}-{time,memory}.pdf`: sześć map median
  czasu oraz szczytowej pamięci pomocniczej i wynikowej z kampanii
  Raportu 3, osobno dla każdej klasy problemu i każdej miary, z własną skalą
  koloru. Obejmują wszystkie 27 wariantów przy 30 konfiguracjach. Mediany
  A* obejmują zadania z osiągalnym celem. Warianty o identycznych medianach
  pamięci, różniące się tylko reprezentacją (a dla liniowego A* także skalą
  heurystyki), mają wspólny panel. Skrypt sprawdza tę równość i przerywa
  pracę, jeśli nie zachodzi,
- `results-rq2-time-map.pdf` i `results-rq2-memory-map.pdf`: mapy median
  czasu i pamięci wielokrotnej Dijkstry i Floyda-Warshalla z kampanii PB2
  dla wszystkich 55 konfiguracji (pięć rozmiarów i jedenaście gęstości).
  Kampanii PB2 nie łączy się na mapach z kampanią Raportu 3,
- `results-effects-size-sssp.pdf`, `results-effects-size-spsp.pdf`,
  `results-effects-memory.pdf`, `results-effects-density.pdf`
  i `results-effects-reachability.pdf`: wykresy rozdziału „Wpływ rozmiaru
  i gęstości grafu” z median kampanii Raportu 3. Pokazują kolejno iloraz
  czasu do wariantu z listą sąsiedztwa i kopcowym wyborem wierzchołka
  w zależności od rozmiaru (osobno SSSP i SPSP, wszystkie gęstości), pamięć
  na wierzchołek (dla Floyda-Warshalla na parę wierzchołków) przy wszystkich
  gęstościach, czas przy 250 i 500 wierzchołkach względem grafu pełnego oraz
  udział zadań z osiągalnym celem w zależności od średniej liczby łuków
  wychodzących z wierzchołka.

Mapa reprezentacji przedstawia **iloraz dwóch median** czasu, macierz/lista, dla kohorty
`all` z `reports/report-3/data/aggregates.csv`. To inna statystyka
niż **mediana 200 ilorazów sparowanych** użyta dla PB1 i PB2. Kolor
na mapie ma wspólną skalę logarytmiczną dla dziewięciu par, nasyconą
przy czterokrotnej przewadze. Tekst w komórce podaje rzeczywisty iloraz
zaokrąglony tylko do prezentacji. Wykresy nie łączą w ranking algorytmów
rozwiązujących różne zadania SPSP, SSSP i APSP.

Macierz pamięci reprezentacji obejmuje wszystkie 30 konfiguracji. Komórki podają
liczbę łuków, koszt bufora macierzy `16|V|^2` B i dolne oszacowanie kosztu
buforów listy `24|V| + 24|E|` B w MB. Kolor odpowiada ilorazowi dolnego
oszacowania listy do kosztu macierzy. Są to obliczenia analityczne, nie pomiary.

Opcjonalny podgląd PNG można zapisać poza repozytorium:

```sh
uv run --no-project --offline --python /usr/bin/python3 \
  reports/report-4/analysis/plot_results.py \
  --previews /tmp/opencode/report4-figures
```

Pozostałe wykresy czasu, pamięci i wpływu heurystyki z Raportu 3
znajdują się w `reports/report-3/figures/`. Dwie dwupanelowe ilustracje
tego samego grafu i pary S–T pokazują kolejno H000/H025 oraz H050/H100.

## Kwartyle i tabele zestawienia końcowego

Dodatek Raportu 3 i `data/rq/aggregates.csv` podają medianę, minimum
i maksimum. Kwartyle dla rozdziału „Końcowe zestawienie wyników” liczy
osobny skrypt z surowych wyników kampanii Raportu 3 (katalogi z
`reports/report-3/data/validation.json`) oraz kampanii PB1 i PB2:

```sh
uv run --no-project --offline --python /usr/bin/python3 \
  reports/report-4/analysis/summarize_results.py
```

Czas instancji jest medianą pięciu powtórzeń, a pamięć i liczniki mają
jedną wartość na instancję. A* jest liczony dla zadań z osiągalnym celem.
Skrypt sprawdza, że ponownie obliczone mediany są równe medianom Raportu 3,
i zapisuje w `reports/report-4/data/summary/`:

- `quartiles.csv`: mediana, kwartyl dolny i górny każdej miary dla każdej
  konfiguracji i wariantu,
- `timing-repetition-spread.csv`: rozstęp pięciu powtórzeń czasu jednej
  instancji odniesiony do ich mediany, podsumowany po instancjach,
- `summary-table.tex` i `counter-table.tex`: tabele 500 wierzchołków
  przy gęstości 1% i 90% z kampanii Raportu 3, wstawiane do rozdziału
  z zestawieniem końcowym. Kwartyle kampanii PB1 i PB2 są tylko
  w `quartiles.csv`,
- `rq1-bfs-pass-ratio-table.tex`: tabela median i kwartyli sparowanych
  ilorazów liczby przejść kolejności BFS do `RQ1-BF-SRC` dla wszystkich
  30 konfiguracji PB1, odczytanych z `data/rq/paired-comparisons.csv`.
  Dlatego `summarize_results.py` uruchamia się po `analyze_results.py`,
- `growth-exponents.csv`: wykładnik wzrostu k mediany czasu oraz szczytowej
  pamięci pomocniczej i wynikowej względem liczby wierzchołków przy stałej
  gęstości, w kampanii Raportu 3. Jest to nachylenie prostej dopasowanej
  metodą najmniejszych kwadratów do punktów (ln |V|, ln mediany), osobno dla
  rozmiarów 100–500 (używanych w raporcie) i 25–500. Obok podano przedział
  k wynikający ze złożoności z Raportu 1 po podstawieniu |E| ≈ ρ|V|²,
- `density-exponents.csv`: wykładnik k mediany czasu względem liczby łuków,
  a więc gęstości, przy 500 wierzchołkach i gęstościach 1–100%, dla całego
  zakresu oraz osobno dla 1–50% i 50–100%, obok oczekiwanego k przy stałym
  |V|,
- `growth-model-table.tex`, `growth-memory-model-table.tex`,
  `growth-example-table.tex`, `growth-time-table.tex`,
  `density-exponent-table.tex` i `growth-memory-table.tex`: tabele
  rozdziału „Porównanie z przewidywaniami teoretycznymi”: złożoność czasowa
  i pamięciowa z oczekiwanym k, obliczenie dla Floyda-Warshalla przy
  gęstości 100% oraz zmierzone k czasu względem rozmiaru, czasu względem
  gęstości i pamięci.
