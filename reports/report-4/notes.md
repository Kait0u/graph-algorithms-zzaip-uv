# Notatki do Raportu 4

## Struktura i prace wymagane przed pisaniem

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

- **Eksperymenty dla pytań badawczych:** PB1 i PB2 nie mają danych; trzeba je
  zaimplementować i zmierzyć.
- **Porównanie algorytmów w obrębie typów zadań:** uwaga metodologiczna z Raportu 1
  (porównywać algorytmy rozwiązujące to samo zadanie).

### Prace implementacyjne

1. **PB1:** Bellman-Ford przechodzący po liście łuków przygotowanej przed pomiarem
   w kilku kolejnościach (crate `experiments-rq1`, obecnie pusty). Szczegóły
   w sekcji „Ustalenia dla PB1”.
2. **PB2:** APSP przez |V| wywołań Dijkstry (lista + kopiec) wobec Floyda-Warshalla
   (crate `experiments-rq2`, obecnie pusty).
3. **Wizualizacja:** program eksportujący przykładowy graf ze współrzędnymi,
   ścieżkę A* i rozwinięte wierzchołki (crate'y `cli` i `demo` są puste).
4. **Analiza:** dopasowanie wykładników w skali log-log, mapa przewagi
   reprezentacji, analityczne oszacowanie pamięci listy i macierzy.

### Podjęte decyzje

- **Rodzaj wag:** eksperymenty prowadzimy na grafach poprawnych dla wszystkich
  czterech algorytmów (dodatnie wagi geometryczne). Wagi ujemne są obsłużone
  testami poprawności. W R4 opisać jako świadome zawężenie, w uzasadnieniu
  i ograniczeniach.
- **Zakres PB2:** ten sam plan konfiguracji co w badaniach głównych (25-500
  wierzchołków, sześć gęstości).
- **Rozrzut wyników:** liczony na etapie analizy z zachowanych pomiarów R3, bez
  nowych pomiarów. Metoda (kwartyle czy przedziały ufności) do wyboru w analizie.
  R1 zapowiadał 95% przedziały ufności dla średniej, R2 i R3 podają mediany.

### Otwarte decyzje

- **Liczniki sprzętowe:** opisać metodę pomiaru czy podać tylko rozumowanie
  (sekcja poniżej).
- **Profil aktualizacji w PB1:** czy zapisywać liczbę aktualizacji w każdym
  przejściu (patrz „Ustalenia dla PB1”).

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
- **Do decyzji:** profil aktualizacji w każdym przejściu. Zdanie z tabeli R1 jest
  wieloznaczne i nie wymaga go wprost. Wymagałby rozszerzenia obserwatora
  i formatu wyników tylko w programie PB1.

### Realizacja

- Dla każdej instancji, przed pomiarem i poza nim, runner buduje listę łuków
  (`Vec<GraphArc>`) w każdej z kolejności. Algorytm tylko iteruje po gotowej
  sekwencji; nie permutuje niczego w trakcie pomiaru.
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
- Do ustalenia przy implementacji: sposób rozstrzygania remisów w kolejnościach
  4-8 (np. według identyfikatora wierzchołka, dla powtarzalności).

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
