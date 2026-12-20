# Notatki do Raportu 4

## Struktura i stan prac

Struktura rozdziałów jest w `main.tex` (komentarze przy sekcjach). Mapowanie
wymagań z PDF-u:

| Wymaganie Raportu 4 | Rozdział |
|---|---|
| Końcowe zestawienie wyników wszystkich algorytmów | Końcowe zestawienie wyników |
| Porównanie ze złożonością teoretyczną | Porównanie z przewidywaniami teoretycznymi |
| Wpływ rozmiaru i gęstości | Wpływ rozmiaru i gęstości grafu |
| Wpływ reprezentacji | Wpływ reprezentacji grafu |
| Warunki wyboru algorytmu | Warunki wyboru algorytmu |
| Wizualizacja grafu i ścieżki | Wizualizacja przykładowego grafu i najkrótszej ścieżki |
| Odpowiedzi na pytania badawcze z Raportu 1 | Odpowiedzi na pytania badawcze |
| Ograniczenia i wnioski | Ograniczenia eksperymentu, Wnioski końcowe |

Dodatkowe rozdziały i dlaczego:

- **Eksperymenty dla pytań badawczych:** PB1 i PB2 mają już kompletne kampanie
  `rq1` i `rq2`. W tym rozdziale opisać warianty, metodę i granice pomiaru,
  a wyniki zinterpretować w rozdziale z odpowiedziami na pytania badawcze.
- **Porównanie algorytmów w obrębie typów zadań:** uwaga metodologiczna z Raportu 1
  (porównywać algorytmy rozwiązujące to samo zadanie).

### Stan implementacji i analizy

1. **PB1:** Bellman-Ford przechodzi po liście łuków przygotowanej przed pomiarem
   w kilku kolejnościach (zestaw `rq1` w istniejących programach pomiarowych).
   Zebrano pełne wyniki. Szczegóły w sekcji „Ustalenia dla PB1”.
2. **PB2:** APSP przez |V| wywołań Dijkstry (lista + kopiec) porównano
   z Floydem-Warshallem w zestawie `rq2`. Zebrano pełne wyniki.
3. **Wizualizacja:** program `demo` wyeksportował przykładowy graf,
   ścieżkę A* i rozwinięte wierzchołki. Rysunek jest już przygotowany.
4. **Dalsza analiza:** walidacja, agregacja PB1/PB2 i mapa przewagi
   reprezentacji są już wykonane. Skrypty, metoda i dane pochodne są
   w `analysis/` oraz `data/rq/`, a wykresy w `figures/`.
   Do opracowania pozostają porównanie wzrostu czasu z teorią i analityczne
   oszacowanie pamięci wejściowej reprezentacji. Robocza interpretacja
   danych PB1 i PB2 znajduje się w `analysis-review.md`.

### Podjęte decyzje

- **Rodzaj wag:** eksperymenty prowadzimy na grafach poprawnych dla wszystkich
  czterech algorytmów (dodatnie wagi geometryczne). Wagi ujemne są obsłużone
  testami poprawności. W R4 opisać jako świadome zawężenie, w uzasadnieniu
  i ograniczeniach.
- **Zakres PB2:** te same rozmiary (25-500 wierzchołków) i ziarna co w badaniach
  głównych, ale jedenaście gęstości: dotychczasowe sześć oraz 30%, 40%, 60%, 70%
  i 80%. Pomiar wykazał, że granica przewagi zależy od rozmiaru grafu.
  Przy 250 i 500 wierzchołkach wielokrotna Dijkstra pozostała szybsza
  według mediany sparowanych czasów także przy 100% gęstości.
  Wcześniejszy szacunek progu 60-75% dla 500 wierzchołków nie potwierdził się.
- **Rozrzut wyników:** dla PB1 i PB2 zapisano kwartyle sparowanych
  ilorazów z 200 instancji oraz liczby wygranych, remisów i przegranych.
  Kwartyle opisują rozrzut instancji, a nie przedział ufności mediany.
  Dla danych R3 nie wyznaczono nowych przedziałów ufności.
  R1 zapowiadał 95% przedziały ufności dla średniej, R2 i R3 podają mediany.
- **Profil aktualizacji w PB1:** nie zapisujemy liczby aktualizacji osobno
  w każdym przejściu. Do analizy używamy liczby iteracji i łącznej liczby
  aktualizacji.
- **Liczniki sprzętowe:** nie włączamy osobnego badania do podstawowego planu R4.
  Zachowujemy istniejące materiały jako możliwy dodatek, jeśli później
  zdecydujemy się wyjaśnić nimi zachowanie wariantów macierzowych.

- **Organizacja programów:** trzy programy pomiarowe (czas, liczniki logiczne,
  pamięć) zostają, bo pomiar pamięci musi działać w osobnym procesie.
  Wybierają zestaw obowiązkowym pierwszym argumentem: `general` (badania
  główne z R2 i R3), `rq1` (PB1) lub `rq2` (PB2). Bez argumentu program się
  nie uruchamia. Puste crate'y `experiments-rq1` i `experiments-rq2` usunięto.
  Zaimplementowane są wszystkie trzy zestawy: `general`, `rq1` i `rq2`.
  Zestaw sam określa listę konfiguracji i prefiks identyfikatorów w wynikach
  (`rq2`: `RQ2-APSPDIJK-LST-HEAP` i `RQ2-FW-MAT`).
- **Nazwy katalogów wyników:** zaczynają się od nazwy zestawu, potem rodzaj
  pomiaru, np. `general_logic_plan_YYYYMMDD_HHMMSS`. Wyniki z R2 i R3 mają
  dawne nazwy, bez prefiksu.
- **Identyfikatory wariantów:** prefiksy `RQ1-` i `RQ2-` (np. `RQ1-BF-SRC`,
  `RQ1-BF-BFS`, `RQ2-APSPDIJK-LST-HEAP`, `RQ2-FW-MAT`).

- **Sprawdzenie wag ujemnych w APSP przez Dijkstrę:** sprawdzamy raz na początku
  APSP, jako część wykonania algorytmu (sekcja „Ustalenia dla PB2”).

- **Rysunek przykładowego grafu:** instancja o indeksie 182 z próby
  (25 wierzchołków, gęstość 5%, ziarno 42), źródło 21 i cel 4,
  dwie dwupanelowe ilustracje A* na tym samym grafie. Pierwsza pokazuje
  H000 i H025, a druga H050 i H100. Ścieżka ma 7 łuków, a A* rozwija
  odpowiednio 13, 9, 8 i 7 wierzchołków. Przy H025 poza ścieżką
  rozwija wierzchołki 10 i 22, przy H050 tylko 10, a przy H100 wszystkie
  rozwinięte leżą na ścieżce. Graf wybrano ze względu na
  czytelność, więc to ilustracja, nie przykład reprezentatywny. W raporcie
  napisać to jednym zdaniem. Dane i rysunek: program `demo` oraz
  `reports/report-4/analysis/plot_example_graph.py`.

- **Pełne kampanie:** wszystkie sześć kampanii `rq1` i `rq2` ukończono
  (łącznie 532 000 udanych rekordów) i zapisano w commicie `02df6d4`.
  Wspólne konfiguracje mają zgodne listy problemów, również z kampanią R3.
  Surowe wyniki są w `project/results/`, a robocze obserwacje
  i plan ich opracowania w `analysis-review.md`.

## Ustalenia dla PB1

### Miary (Raport 1)

- Scenariusz PB1: liczba iteracji pętli głównej przed wcześniejszym zakończeniem
  oraz łączny czas działania. To miary główne.
- Tabela mierzonych wielkości: iteracje jako „kluczowy wskaźnik dynamiki
  zbieżności w zależności od kolejności łuków w PB1”; aktualizacje „pozwalają
  śledzić postęp zbieżności w kolejnych iteracjach Bellmana–Forda (PB1)”.
- Zdanie po tabeli: PB1 i PB2 mierzone „dokładnie w tych samych kategoriach” co
  badania główne. Stąd uzupełniająco: aktualizacje, porównania, operacje na
  strukturach i pamięć.
- Liczba iteracji obejmuje ostatnie przejście bez zmian, więc dla osiągalnych
  wierzchołków wynosi co najmniej 2.
- Nie zbieramy profilu aktualizacji w poszczególnych przejściach. Zdanie z tabeli
  R1 jest wieloznaczne i nie wymaga go wprost.

### Realizacja

- Nowa reprezentacja `ArcList` (`graphs.rs`) przechowuje łuki w podanej
  kolejności, a `arcs()` zwraca je dokładnie w niej. `arcs()` jest teraz metodą
  `GraphRepresentation`, więc `Graph::arcs()` tylko deleguje do reprezentacji.
  Dla listy i macierzy sąsiedztwa kolejność łuków się nie zmieniła
  (sprawdzone porównaniem sekwencji przed i po zmianie). `outgoing_arcs`,
  `arc_exists` i `get_arc` przeglądają całą listę, więc `ArcList` służy tylko
  Bellmanowi-Fordowi w PB1.
- Kolejności są w osobnym module `arc_orders.rs` (enum `ArcOrder`, funkcja
  `ordered_arcs`); `ArcList` nie zna kryteriów sortowania. Wszystkie kolejności
  zaczynają od łuków posortowanych po (początek, koniec).
- Dla każdej instancji, przed pomiarem i poza nim, runner buduje graf `ArcList`
  w każdej z ośmiu kolejności. Wszystkie przygotowane listy pozostają
  dostępne podczas pomiarów wariantów tej instancji i są zwalniane dopiero
  po jej zakończeniu. Algorytm tylko iteruje po gotowej sekwencji,
  nie permutuje niczego w trakcie pomiaru.
- Zestaw `rq1` zawiera też `BF-LST` z badań głównych (w wynikach `RQ1-BF-LST`)
  jako odniesienie do R3 na odpowiadających im instancjach. `RQ1-BF-SRC`
  korzysta z listy łuków, a `RQ1-BF-LST` z listy sąsiedztwa.
  Ich liczniki logiczne są identyczne na wszystkich 6000 sparowanych
  instancjach, ale zmierzone czasy się różnią. `LST` nie jest dziewiątą
  kolejnością łuków i tej różnicy nie należy przedstawiać jako efektu
  porządkowania. Nie przypisujemy jej jednej niezweryfikowanej przyczynie.
  Opis zmian w implementacji: `implementation-changes.md`.
- Ziarno kolejności losowej to ziarno problemów powiększone o numer instancji,
  więc trzy programy pomiarowe budują tę samą listę.
- Relaksacja, wcześniejsze zakończenie i liczniki jak w obecnym Bellmanie-Fordzie.
- Wyniki porównują kolejności między sobą; nie zastępują porównania lista-macierz
  z R3.

### Kolejności (8 wariantów)

1. Według wierzchołka początkowego (odniesienie, jak warianty z R3).
2. Odwrócona względem pierwszej (R1).
3. Losowa, przetasowana z ustalonym ziarnem osobno dla każdej instancji (R1).
4. Według stopnia wychodzącego wierzchołka początkowego łuku, malejąco.
5. Jak 4, rosnąco.
6. Według stopnia wychodzącego wierzchołka końcowego łuku, malejąco.
7. Jak 6, rosnąco.
8. Według odległości początku łuku od źródła w liczbie łuków (BFS), rosnąco.
   Odniesienie sprzyjające propagacji; zależy od źródła i wykracza poza R1.

Uwagi:

- R1 mówi o „kolejności pierwotnej z generatora”, ale nie jest ona jednolita:
  do 50% gęstości generator losuje kody łuków w praktycznie losowej kolejności,
  powyżej 50% dodaje je rosnąco. Dlatego kolejność 1 zdefiniowano wprost; w R4
  opisać zmianę jednym zdaniem.
- Generator losuje zadaną liczbę łuków spośród wszystkich par, więc stopnie są
  prawie jednakowe (np. 500 wierzchołków i 50%: średnio ok. 250, odchylenie
  ok. 11). Efektu kolejności 4-7 należy się spodziewać głównie w grafach rzadkich.
- Remisy w kolejnościach 4-8 rozstrzyga para (początek, koniec): łuki są najpierw
  sortowane po numerach wierzchołków, potem stabilnie po kryterium. Wynik nie
  zależy więc od kolejności generatora.
- Łuki wychodzące z wierzchołków nieosiągalnych od źródła są w kolejności 8 na
  końcu (odległość maksymalna). Nie wpływa to na wynik, bo z takiego wierzchołka
  nic się nie relaksuje.
- Kolejność losowa (3) jest tasowana jawnie, bo generator zwraca łuki losowo tylko
  do 50% gęstości; powyżej niej są już rosnąco, jak w kolejności 1.

## Ustalenia dla PB2

### Miary i plan

- Miary główne: czas i pamięć. Uzupełniająco liczniki logiczne (jak w R1 dla PB2).
- Te same rozmiary (25-500 wierzchołków), ziarna i liczba 200 grafów
  na konfigurację co w badaniach głównych, ale jedenaście gęstości
  (wspólne sześć oraz 30%, 40%, 60%, 70% i 80%).
- Porównanie: |V| wywołań Dijkstry z kopcem na liście sąsiedztwa (`RQ2-APSPDIJK-LST-HEAP`)
  wobec Floyda-Warshalla na macierzy (`RQ2-FW-MAT`).

### Realizacja

- APSP przez Dijkstrę jest w `graph-core/src/algorithms/experimental/apsp_dijkstra.rs`.
  Są dwie wersje, `LinearDijkstraAPSP` i `HeapDijkstraAPSP`, a w PB2 używamy tylko
  wersji z kopcem. Wspólna pętla po źródłach jest w prywatnej cesze, a istniejące
  implementacje Dijkstry nie zostały zmienione.
- Wynik ma ten sam format co u Floyda-Warshalla (macierz odległości i poprzedników).
  Test poprawności sprawdza równość odległości z Floydem-Warshallem.
- Liczniki logiczne sumują się po wszystkich źródłach, bo każde wywołanie dostaje
  tego samego obserwatora.

### Sprawdzenie wag ujemnych

- Pojedyncza Dijkstra zaczyna od sprawdzenia wag ujemnych, które przegląda
  wszystkie łuki i w wersji z licznikami zalicza je jako operacje na strukturach
  i porównania. W APSP wywołanie go przy każdym z |V| źródeł zawyżałoby koszt,
  którego Floyd-Warshall nie ma.
- Dlatego APSP sprawdza wagi raz, na początku, jako część wykonania algorytmu
  (z tym samym obserwatorem, więc liczniki i czas je zawierają). Przy wadze
  ujemnej zwraca ten sam błąd co pojedyncza Dijkstra. Potem woła Dijkstrę
  w wersji bez sprawdzenia.
- W `dijkstra.rs` dodano w tym celu `run_unchecked` i `run_unchecked_with_metrics`
  (widoczne tylko w crate, bo przy ujemnej wadze dają błędny wynik bez błędu)
  oraz prywatny enum `WeightCheck`. Zwykłe `run` i `run_with_metrics` zachowują
  się jak dotąd, więc wyniki badań głównych nie są dotknięte.
- Do dopracowania później, jeśli będzie potrzeba: pomiar obu wariantów
  (z jednym sprawdzeniem i z |V| sprawdzeniami).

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

### Możliwy dodatek do Raportu 4

Na razie nie uwzględniamy osobnego badania liczników sprzętowych w R4. Zachowujemy
je jako możliwy dodatek o zależności między liczbą operacji logicznych a czasem.
Jeśli z niego skorzystamy, trzeba będzie odróżnić wyniki pomiaru od hipotezy
dotyczącej przyczyny obserwowanego efektu.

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
