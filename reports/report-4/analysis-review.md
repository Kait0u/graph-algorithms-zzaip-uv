# Robocza analiza wyników i plan Raportu 4

Stan na 18 grudnia 2026 r. To dokument do dyskusji, nie gotowy tekst raportu
ani zamiennik danych źródłowych. Wnioski poniżej dotyczą zmierzonych konfiguracji
i opisanej granicy pomiaru.

## 1. Źródła i sposób czytania liczb

- Nowe dane to sześć kampanii w `project/results/rq1_*_plan_*` i
  `project/results/rq2_*_plan_*`, zapisanych w commicie `02df6d4`. Wspólne
  zestawy mają 200 instancji na scenariusz, jeden pomiar liczników i pamięci
  oraz pięć pomiarów czasu po trzech niemierzonych rozgrzewkach na serię.
- Punktem odniesienia dla badań głównych jest kampania Raportu 3 wskazana przez
  `project/results/report3_campaign_warmup3_20261208/manifest.json`.
  Jej gotowe agregaty są w `reports/report-3/data/aggregates.csv`, a metoda
  w `reports/report-3/analysis/README.md`. Nie należy bez zastrzeżeń
  interpretować bezwzględnych różnic czasu między kampanią R3 i nowymi
  kampaniami jako skutku zmiany algorytmu.
- Dla czasu najpierw biorę medianę pięciu powtórzeń **tej samej instancji**,
  potem medianę po 200 instancjach. Każdy podany iloraz czasów jest medianą
  **200 ilorazów sparowanych instancji**, a nie ilorazem dwóch median grupowych.
  Stąd niewielkie różnice między ilorazem a podanymi obok czasami.
  Liczniki i pamięć mają jeden pomiar na instancję. Czasy w tabelach podaję
  w mikrosekundach, pamięć w bajtach.
- Porównania między wariantami w ramach jednego zestawu obejmują te same
  identyfikatory problemów. Przy RQ1 i RQ2 nie dzielę danych według
  `destination_accessible`, ponieważ oba algorytmy rozwiązują odpowiednio
  zadania SSSP i APSP, a nie pojedynczą parę źródło–cel. Przy późniejszej
  interpretacji A* z R3 ten podział nadal ma znaczenie.

## 2. Kontrola danych

| Zestaw | Pomiar | Scenariusze | Rekordy | Nieudane |
|---|---|---:|---:|---:|
| `rq1` | liczniki | 30 | 54 000 | 0 |
| `rq1` | pamięć | 30 | 54 000 | 0 |
| `rq1` | czas | 30 | 270 000 | 0 |
| `rq2` | liczniki | 55 | 22 000 | 0 |
| `rq2` | pamięć | 55 | 22 000 | 0 |
| `rq2` | czas | 55 | 110 000 | 0 |

Sprawdziłem identyfikatory wariantów, każdą parę `(problem_id, wariant)`,
numery powtórzeń, jednostki, wartości metadanych i kompletność 200 problemów
na scenariusz. Dla wspólnych 30 konfiguracji listy problemów w sześciu
kampaniach są takie same. Są również identyczne z listami problemów kampanii
czasowej R3 dla tych konfiguracji. Zgodność pól `problems.csv` i ziaren
generatora nie jest niezależnym porównaniem samych definicji grafów, których
pliki wynikowe nie przechowują. Nie wykryłem brakujących ani nieudanych
rekordów w 532 000 pomiarów.

**Ograniczenie proweniencji:** w nowych sześciu katalogach nie ma odpowiednika
manifestu R3 z kodem wyjścia procesów, sumami plików binarnych, stanem
stanowiska i parametrami uruchomienia. Commit zabezpiecza surowe CSV w lokalnym
Git, ale nie jest kopią poza komputerem. W raporcie nie należy przypisywać
nowej kampanii parametrów stanowiska R3 bez osobnej weryfikacji.
Warianty wykonywano w stałej kolejności, a stanowisko nie było całkowicie
odizolowane. Jest to dodatkowe ograniczenie interpretacji małych różnic czasu.

## 3. PB1. Kolejność łuków w algorytmie Bellmana-Forda

Najwyraźniejszy sygnał dotyczy kolejności `RQ1-BF-BFS`, która układa łuki
według liczby krawędzi dzielących ich początek od źródła. W porównaniu
z `RQ1-BF-SRC` wymagała mniej przejść na **4309 z 6000** sparowanych grafów,
tyle samo na 1690 i więcej na jednym grafie (`n=500`, gęstość 5%,
`problem_id=7`, pięć zamiast czterech). Nie jest więc poprawne stwierdzenie,
że BFS zawsze zmniejsza liczbę przejść.

Przykład przy 500 wierzchołkach. Podane czasy to osobne mediany z 200 instancji,
a kolumna `SRC/BFS` to mediana sparowanych ilorazów czasu.

| Gęstość | Iteracje SRC | Iteracje BFS | Czas LST [µs] | Czas SRC [µs] | Czas BFS [µs] | SRC/BFS |
|---|---:|---:|---:|---:|---:|---:|
| 1% | 7 | 4 | 27,1 | 21,4 | 15,4 | 1,39 |
| 5% | 5 | 4 | 90,2 | 67,0 | 50,8 | 1,30 |
| 20% | 4 | 3 | 247,6 | 190,5 | 140,5 | 1,33 |
| 50% | 4 | 3 | 498,6 | 410,7 | 336,2 | 1,21 |
| 90% | 3 | 3 | 777,9 | 687,8 | 588,5 | 1,16 |
| 100% | 3 | 3 | 834,7 | 760,0 | 655,4 | 1,16 |

Przy 90% i 100% równość **median** liczby iteracji nie oznacza równości
wyników na każdej instancji. Przy 500 wierzchołkach i 100% gęstości BFS
zmniejszył liczbę iteracji w 112 przypadkach, a w 88 dał remis.

Istotne doprecyzowania:

1. `RQ1-BF-SRC` i `RQ1-BF-LST` mają identyczne cztery zliczane wielkości
   logiczne na wszystkich 6000 sparowanych instancji. Mimo tego `SRC`
   jest w przykładowej tabeli szybszy od `LST`. Jest to różnica wykonania
   wariantów i reprezentacji, nie dowód na zmianę liczby relaksacji.
   Nie przypisywałbym jej bez pomiarów konkretnej przyczyny sprzętowej.
2. Sortowanie łuków i wyznaczenie kolejności BFS odbywa się **przed pomiarem**.
   Wynik czasu dotyczy uruchomienia algorytmu na gotowej reprezentacji, nie
   całkowitego kosztu otrzymania kolejności i rozwiązania zadania. BFS zna
   też źródło problemu. To trzeba wyraźnie napisać przed rekomendowaniem
   kolejności w zastosowaniu praktycznym.
3. Mediana pamięci pomocniczej wariantów `LST`, `SRC` i `BFS` przy
   `n=500` wynosi około 15,6 KiB w każdej z sześciu gęstości. Pomiar
   nie obejmuje przygotowanych list łuków, więc nie dowodzi równego
   całkowitego zużycia pamięci.
4. Pozostałe porządki nie mają równie jednoznacznego efektu. Na przykład
   przy `n=500` i 5% kolejność losowa miała mniej iteracji od `SRC`
   na 42 grafach, tyle samo na 85 i więcej na 73. Sortowania według
   stopnia należy analizować jako porównanie **sparowane**, ponieważ
   ich mediana iteracji bywa równa medianie `SRC`, choć pojedyncze grafy
   dają różne wyniki. Dla grafu pełnego stopnie są jednakowe, co tłumaczy
   brak różnic liczników między `SRC` i wariantami stopniowymi przy
   `n=500`, 100% gęstości. Nie trzeba na siłę wyznaczać jednego
   „zwycięzcy” wśród wszystkich ośmiu kolejności.

Robocza odpowiedź na PB1: kolejność ma znaczenie, szczególnie gdy
wykorzystuje informację o odległości od źródła. Przygotowanie tej informacji
nie mieści się w zmierzonej granicy czasu, a same reguły oparte na stopniach
nie dają uniwersalnej przewagi.

## 4. PB2. Wielokrotna Dijkstra wobec Floyda-Warshalla

W tabeli `D/F < 1` oznacza przewagę czasową wielokrotnej Dijkstry
(`RQ2-APSPDIJK-LST-HEAP`) nad Floydem-Warshallem (`RQ2-FW-MAT`).
Ostatnia kolumna podaje liczbę z 200 grafów, na których mediana pięciu
czasów Dijkstry jest niższa od mediany czasów Floyda-Warshalla.

| Wierzchołki | Gęstość | D/F, mediana par | Grafy z szybszą Dijkstrą |
|---:|---:|---:|---:|
| 25 | 5% | 0,88 | 155 |
| 25 | 20% | 1,03 | 90 |
| 50 | 60% | 0,99 | 103 |
| 50 | 70% | 1,08 | 55 |
| 100 | 80% | 0,96 | 161 |
| 100 | 90% | 1,01 | 76 |
| 250 | 100% | 0,95 | 177 |
| 500 | 1% | 0,20 | 200 |
| 500 | 50% | 0,61 | 200 |
| 500 | 100% | 0,96 | 174 |

Punkt zmiany przewagi **zależy od liczby wierzchołków**. W zakresie
próbkowanych gęstości leży między 5% i 20% dla `n=25`,
między 60% i 70% dla `n=50` oraz między 80% i 90% dla `n=100`,
jeśli za kryterium przyjąć medianę sparowanego ilorazu czasu.
Nie jest to dokładne położenie progu między zmierzonymi punktami.
Przy `n=250` i `n=500` Dijkstra była szybsza według tego kryterium
nawet przy 100% gęstości. Wcześniejszy roboczy szacunek progu 60–75%
dla 500 wierzchołków **nie potwierdził się**. Nie wolno go utrzymywać
we wnioskach ani ekstrapolować progu poza badany zakres.

Blisko granicy różnice są małe. Przy `n=500`, 100% gęstości mediany
czasów wynoszą około 98,4 ms dla Dijkstry i 101,7 ms dla
Floyda-Warshalla, a mediana sparowanego ilorazu wynosi 0,963.
Kwartyle sparowanego ilorazu wynoszą w przybliżeniu 0,938 i 0,993.
Przy `n=250`, 100% jest to około 12,0 ms wobec 12,7 ms
i iloraz 0,945. Dla `n=25` wywołania trwają tylko kilka do
kilkudziesięciu mikrosekund, a rozrzut pięciu powtórzeń jest
znaczny. O granicach przewagi małych grafów warto pisać ostrożnie,
podając również udział sparowanych przypadków i nie utożsamiając
nieznacznej różnicy median z uniwersalnym wyborem.

Pamięć pomocnicza jest zbliżona. Przy `n=500`, 100% gęstości mediana
wynosi 8 048 576 bajtów dla Dijkstry i 8 024 000 bajtów dla
Floyda-Warshalla, czyli różnica wynosi około 0,3% wartości
Floyda-Warshalla. Przy `n=25`, 100% jest to odpowiednio 21 968
i 21 200 bajtów, około 3,6%. Szczyt alokacji obejmuje struktury
pomocnicze i wynik, lecz **nie obejmuje pamięci wejściowej reprezentacji
grafu**. Nie wolno zatem pisać, że całkowita pamięć obu metod
jest taka sama ani porównywać bez uzupełnienia kosztu listy i macierzy.
Liczniki logiczne są uzupełnieniem, a nie bezpośrednim przelicznikiem
na czas wykonania. Przykładowo dla `n=500`, 100% mediana porównań
wynosi około 250 mln dla Dijkstry i 376 mln dla Floyda-Warshalla.

Robocza odpowiedź na PB2: dla małych grafów i wysokich gęstości
Floyd-Warshall zyskuje przewagę, lecz granica zmienia się wraz
z rozmiarem. Dla 250 i 500 wierzchołków w tej próbie wielokrotna
Dijkstra pozostaje szybsza także na grafach pełnych. Wskazówki
praktyczne muszą uwzględniać typ wag, reprezentację, koszt przygotowania
grafu i fakt, że wyniki pochodzą z jednego stanowiska.

## 5. Co już wiemy z badań głównych Raportu 3

Nowe PB1 i PB2 są tylko częścią R4. Dla pozostałych wymaganych rozdziałów
punktem wyjścia są gotowe agregaty, wykresy i pełne tabele z R3.
W `reports/report-3/main.tex`, w rozdziale „Wyniki eksperymentów”,
udokumentowano między innymi:

- przy 500 wierzchołkach przewagę listy nad macierzą dla Bellmana-Forda,
  około 40-krotną przy 1% gęstości i około 1,2-krotną dla grafu pełnego.
- wzrost czasu Floyda-Warshalla o czynnik około 7800 przy zwiększeniu
  liczby wierzchołków z 25 do 500 w grafie pełnym, bliski sześciennemu
  przewidywaniu `20³ = 8000`.
- spadek liczby rozwinięć A* przy mocniejszej heurystyce na osiągalnych
  zadaniach, bez koniecznego spadku szczytowej pamięci kopca.
- maksimum czasu wariantów macierzowych Dijkstry i Bellmana-Forda przy
  około 50% gęstości dla 500 wierzchołków, mimo większej liczby łuków
  w grafach gęstszych.

To nie są nowe wyniki obliczone z RQ1 i RQ2. Dla R4 warto
ponownie pobrać dokładne wartości z `reports/report-3/data/aggregates.csv`,
oddzielić obserwację od mechanistycznego wyjaśnienia i nie powielać
pełnych tabel R3. Porównania czasów SSSP, SPSP i APSP nie tworzą
wspólnego rankingu, nawet jeśli pojawiają się w jednym zestawieniu.
Rysunek przykładowego grafu jest już przygotowany w
`reports/report-4/figures/example-graph.pdf` i pozostaje ilustracją,
nie losowo wybraną reprezentatywną instancją.

## 6. Co zmienić w planie i układzie tekstu

1. **Najpierw odtwarzalna analiza, potem zdania do PDF.** Utrwalić
   walidację, agregaty dwustopniowe i sparowane porównania w skrypcie
   oraz plikach pochodnych. Powyższe liczby są wstępną analizą
   surowych CSV, a nie jeszcze tabelami wygenerowanymi do raportu.
   Surowych kampanii nie nadpisywać.
2. **PB1 przedstawić w dwóch miarach.** Wykres lub tabela pokazująca
   medianę liczby przejść i liczbę sparowanych wygranych, remisów
   i przegranych wobec `SRC`, a obok czasy wykonania na gotowym grafie.
   Osobno wyjaśnić różnicę między `SRC` i `LST` przy identycznych
   licznikach oraz granicę pomiaru dla BFS. Wystarczą reprezentatywne
   liczby w tekście, pełne dane mogą znaleźć się w dodatku.
3. **PB2 pokazać jako mapę rozmiar × gęstość.** Wykres ilorazu czasów
   sparowanych z linią odniesienia równą 1 dla pięciu rozmiarów
   dobrze pokaże zmianę granicy. Dodać tabelę dla punktów blisko
   zmiany przewagi oraz wybranych wyników pamięci. Nie rysować
   „progu 500 wierzchołków”, którego w danych nie ma.
4. **Nie powtarzać tych samych wyników w kilku rozdziałach.**
   W `Eksperymentach dla pytań badawczych` opisać metodę,
   warianty i granicę pomiaru. W `Odpowiedziach na pytania badawcze`
   podać dane, interpretację i odpowiedź PB1/PB2. W rozdziale
   `Porównanie algorytmów w obrębie typów zadań` odwołać się do PB2
   zamiast drugi raz drukować tabelę APSP. Dane główne R3
   wykorzystywać w osobnych rozdziałach o teorii, gęstości,
   reprezentacji i A*, z odsyłaczem do jego pełnych tabel.
5. **Zakres dalszych ustaleń.** Wybrać sposób podawania niepewności
   blisko granicy, na przykład kwartyle sparowanych ilorazów
   oraz udział instancji z przewagą, ewentualnie przedział
   wyznaczony metodą bootstrap na poziomie instancji.
   Nie potrzebujemy nowych pomiarów, aby zacząć pisać R4.
   Suplement z licznikami sprzętowymi pozostaje opcjonalny.

### Uwaga o istniejących notatkach

`reports/report-4/notes.md` i `implementation-changes.md` powstały
przed pełną kampanią. Zawierają między innymi nieaktualny szacunek
progu PB2, wzmianki o braku danych oraz opis czasu życia list łuków,
który trzeba skonfrontować z bieżącym `runner.rs`. Nie poprawiałem
tych plików, ponieważ są osobnym materiałem roboczym. Przed
przenoszeniem ich fragmentów do `main.tex` trzeba je zaktualizować.
