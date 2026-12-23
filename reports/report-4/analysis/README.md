# Analiza eksperymentów Raportu 4

Polecenia uruchamiaj z katalogu głównego repozytorium, w podanej kolejności.
Skrypty czytają surowe wyniki i ich nie zmieniają. Nie wykonują pomiarów
i nie wymagają budowania projektu Rust.

```sh
uv run --no-project --offline --python /usr/bin/python3 \
  reports/report-4/analysis/analyze_results.py
uv run --no-project --offline --python /usr/bin/python3 \
  reports/report-4/analysis/summarize_results.py
uv run --no-project --offline --python /usr/bin/python3 \
  reports/report-4/analysis/plot_results.py
uv run --no-project --offline --python /usr/bin/python3 \
  reports/report-4/analysis/plot_example_graph.py
```

Dwa ostatnie skrypty wymagają Matplotliba w wybranym interpreterze Pythona.
Pozostałym wystarcza biblioteka standardowa.

## Dane wejściowe

Katalogi sześciu kampanii PB1 i PB2 są wymienione w stałej `CAMPAIGNS` w pliku
`experiment_campaigns.py`, który czyta i sprawdza dane:

- wyniki liczników i pamięci dodano do repozytorium w commicie `743390b`,
- czas zmierzono ponownie w warunkach Raportu 3 (rdzeń 14, tryb `performance`,
  trzy rozgrzewki na serię) skryptem
  `project/scripts/run_pb_timing_campaigns.py` z commitu `84d84e6`. Przebieg
  opisuje `project/results/pb_timing_campaign_20261221/manifest.json`, w którym
  ten commit ma skrót `15fc708` sprzed scalenia gałęzi.

Zestawienia i część wykresów korzystają też z kampanii Raportu 3.

## Agregacja PB1 i PB2: `analyze_results.py`

Skrypt najpierw sprawdza konfiguracje, metadane, kompletność powtórzeń,
jednostki, identyfikatory wariantów i flagi powodzenia. Porównuje też listy
problemów między pomiarami oraz z 30 wspólnymi konfiguracjami Raportu 3. Jest
to kontrola metadanych, a nie samych grafów. Poprawność odległości sprawdzają
testy `graph-core`.

Czas instancji to mediana pięciu powtórzeń. Liczniki i pamięć mają jeden pomiar
na instancję. Ilorazy wariantów są liczone osobno dla każdej z 200 instancji,
a potem podsumowane medianą i kwartylami.

Wyniki trafiają do `reports/report-4/data/rq/`:

| Plik | Zawartość |
| --- | --- |
| `aggregates.csv` | 2170 agregatów: mediana, minimum i maksimum po instancjach |
| `paired-comparisons.csv` | 620 porównań: czas i liczba przejść ośmiu wariantów PB1 względem `RQ1-BF-SRC`, pamięć SRC względem BFS oraz czas i pamięć obu algorytmów PB2 |
| `rq1-iteration-outcomes.csv` | liczba grafów, na których liczba przejść zmalała, wzrosła lub się nie zmieniła względem `RQ1-BF-SRC` |
| `validation.json` | wyniki kontroli, opis metody, wersja Pythona i sumy SHA-256 danych oraz skryptów |

Kolumny `numerator_wins`, `ties` i `denominator_wins` podają, na ilu instancjach
mniejszą wartość miał pierwszy wariant, był remis albo mniejszą wartość miał
drugi. Pamięć obejmuje alokacje pomocnicze i wynik, bez wejściowej
reprezentacji grafu. Czas PB1 nie obejmuje przygotowania kolejności łuków, czyli
przejścia BFS i sortowania.

Opcje `--repository` i `--output` zmieniają położenie repozytorium i katalogu
wyników.

## Kwartyle i tabele: `summarize_results.py`

Skrypt liczy kwartyle z surowych wyników kampanii Raportu 3, PB1 i PB2, bo pliki
`aggregates.csv` mają tylko medianę, minimum i maksimum. Sprawdza przy tym, czy
jego mediany zgadzają się z medianami Raportu 3. A* jest liczony tylko dla zadań
z osiągalnym celem. Dane do tabeli z ilorazami liczby przejść pochodzą
z `paired-comparisons.csv`, dlatego najpierw trzeba uruchomić
`analyze_results.py`.

Wyniki trafiają do `reports/report-4/data/summary/`:

| Plik | Zawartość |
| --- | --- |
| `quartiles.csv` | mediana i kwartyle każdej miary dla każdej konfiguracji i wariantu |
| `timing-repetition-spread.csv` | rozstęp pięciu powtórzeń czasu podzielony przez ich medianę |
| `growth-exponents.csv` | wykładnik wzrostu czasu i pamięci względem liczby wierzchołków przy stałej gęstości |
| `density-exponents.csv` | wykładnik wzrostu czasu względem liczby łuków przy 500 wierzchołkach, dla gęstości 1–100%, 1–50% i 50–100% |
| `summary-table.tex`, `counter-table.tex` | wyniki Raportu 3 dla 500 wierzchołków i gęstości 1% oraz 90% |
| `rq1-bfs-pass-ratio-table.tex` | iloraz liczby przejść BFS do SRC w 30 konfiguracjach PB1 |
| `growth-*.tex`, `density-exponent-table.tex` | tabele rozdziału „Porównanie z przewidywaniami teoretycznymi” |

Wykładnik to nachylenie prostej dopasowanej metodą najmniejszych kwadratów do
logarytmów rozmiaru i mediany. Raport używa dopasowania dla 100–500
wierzchołków, a plik CSV zawiera też dopasowanie dla 25–500. Obok podano
wartości oczekiwane na podstawie złożoności z Raportu 1.

## Wykresy wyników: `plot_results.py`

Skrypt zapisuje 21 plików PDF w `reports/report-4/figures/`. Opcja
`--previews /tmp/report4-figures` dodatkowo zapisuje podglądy PNG we wskazanym
katalogu.

| Plik | Zawartość |
| --- | --- |
| `results-rq1-iterations.pdf` | PB1: mediana liczby przejść |
| `results-rq1-iteration-balance.pdf` | PB1: liczba grafów z mniejszą i większą liczbą przejść niż SRC |
| `results-rq1-time-ratio.pdf` | PB1: mediana ilorazów czasu wariant/SRC |
| `results-rq1-update-ratio.pdf` | PB1: iloraz median liczby aktualizacji wariant/SRC |
| `results-rq2-time-ratio.pdf` | PB2: mediana ilorazów czasu Dijkstra/Floyd-Warshall oraz czasy przy 500 wierzchołkach |
| `results-rq2-advantage-map.pdf` | PB2: ten sam iloraz i liczba grafów, na których szybsza była Dijkstra |
| `results-rq2-{time,memory}-map.pdf` | PB2: mediany czasu i pamięci |
| `results-representation-map.pdf` | Raport 3: iloraz czasu macierz/lista dla dziewięciu par wariantów |
| `results-representation-memory-map.pdf` | obliczony rozmiar buforów macierzy i listy sąsiedztwa |
| `results-summary-{sssp,spsp,apsp}-{time,memory}.pdf` | Raport 3: mediany czasu i pamięci 27 wariantów |
| `results-effects-size-{sssp,spsp}.pdf` | Raport 3: czas względem wariantu z listą i kopcem, zależnie od rozmiaru |
| `results-effects-memory.pdf` | Raport 3: pamięć na wierzchołek, a dla Floyda-Warshalla na parę wierzchołków |
| `results-effects-density.pdf` | Raport 3: czas względem grafu pełnego przy 250 i 500 wierzchołkach |
| `results-effects-reachability.pdf` | Raport 3: udział zadań z osiągalnym celem |

Przy odczytywaniu wykresów trzeba pamiętać, że:

- `results-representation-map.pdf` i `results-rq1-update-ratio.pdf` pokazują
  iloraz dwóch median, a wykresy czasu PB1 i PB2 medianę 200 ilorazów. To różne
  statystyki,
- na mapie reprezentacji kolor nie zmienia się już powyżej czterokrotnej
  przewagi. Dokładny iloraz podaje liczba w komórce,
- obwódka na mapie przewagi PB2 oznacza, że Dijkstra była szybsza na 51–149
  z 200 grafów, czyli kwartyle ilorazu obejmują 1,
- LST ma te same liczniki co SRC, więc nie ma go na wykresach bilansu przejść
  i aktualizacji,
- na mapach zbiorczych mediany A* obejmują tylko zadania z osiągalnym celem,
  a warianty o identycznych medianach pamięci mają wspólny panel. Skrypt
  przerywa pracę, jeśli te mediany się różnią,
- rozmiary buforów to obliczenia, a nie pomiary: `16|V|^2` B dla macierzy i co
  najmniej `24|V| + 24|E|` B dla listy.

## Przykładowy graf: `plot_example_graph.py`

Skrypt rysuje graf z `reports/report-4/data/example-graph/`, wyeksportowany
programem `demo`. Zapisuje `example-graph.pdf` dla H000 i H025 oraz
`example-graph-h050-h100.pdf` dla H050 i H100. Obie ilustracje pokazują ten sam
graf, wybrany dla czytelności, a nie jako reprezentatywny przykład. Eksport
opisuje [README projektu](../../../project/README.md).
