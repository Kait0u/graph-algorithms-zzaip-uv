# Raporty do Projektu 1

## Personalizacja

Dane na stronach tytułowych wszystkich czterech raportów ustawia się w pliku
`shared/report-resources.tex`:

- imię i nazwisko, numer albumu i grupa,
- uczelnia i kierunek,
- przedmiot i prowadząca,
- miejsce i data (domyślnie dzień kompilacji).

## Kompilacja

Uruchamiaj kompilację z katalogu danego raportu, np.:

```bash
cd report-1
latexmk -pdf main.tex
```

Wymagane są standardowe pakiety TeX Live, w szczególności `babel-polish`,
`algorithm`, `algpseudocode` i `cleveref`.

## Zasady stylu

- Raporty są po polsku i używają klasy `report`.
- Format to A4 z lewym marginesem 30 mm i pozostałymi po 25 mm.
- Typografia, nagłówki, stopki, podpisy, listingi i pseudokod są
  zdefiniowane w `shared/report-style.sty`. Nie kopiuj preambuły do
  poszczególnych raportów.
- Wspólna baza BibTeX jest w `shared/references.bib`. Do bibliografii raportu
  trafiają tylko źródła, które cytuje przez `\cite{klucz}`.
- Cytowania mają styl numeryczny IEEE (`IEEEtran`).
- Diagramy można rysować w TikZ. Style `graph vertex`, `graph edge`,
  `graph arrow`, `diagram box` i `diagram arrow` są w
  `shared/report-style.sty`, a przykład w `report-1/figures/graph-types.tex`.
