<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/warszawa-dusk.jpg">
  <img src="media/warszawa-day.jpg" width="100%" alt="Warszawa 3D — panorama centrum z Varso Tower, Złotą 44 oraz Pałacem Kultury i Nauki">
</picture>

<p align="center">
  <a href="https://the0kan.github.io/warszawa-3d/?lang=pl"><img src="media/explore-pl.svg" width="264" height="48" alt="Odkryj Warszawę w 3D"></a>
</p>

<p align="center">
  <a href="../README.md">English</a> · <strong>Polski</strong>
  &nbsp;&nbsp;│&nbsp;&nbsp;
  <a href="#uruchomienie">Uruchomienie</a> · <a href="#cztery-widoki-warszawy">Galeria</a> · <a href="DATA.md">Źródła danych</a> · <a href="DEVELOPMENT.md">Dla programistów</a>
</p>

# Warszawa 3D

Przyjrzyj się zegarowi na Pałacu Kultury i Nauki, a potem zjedź kamerą nad torowisko przy rondzie ONZ. **Warszawa 3D** to interaktywny atlas Warszawy i okolic, który obejmuje obie strefy biletowe WTP. Łączy sieć ulic, pomiary dachów i autorskie modele charakterystycznych budynków w jednej scenie Three.js.

Wybierz jeden z **25 widoków**, podążaj za tramwajem w centrum albo wyszukaj adres pod Warszawą. Kliknij budynek, żeby sprawdzić, skąd pochodzi informacja o jego wysokości. Interfejs jest dostępny **po polsku i angielsku**.

## Uruchomienie

Zainstaluj [Node.js 24](https://nodejs.org/). Użyj przeglądarki z włączonym przyspieszeniem sprzętowym oraz obsługą WebGL 2 i `DecompressionStream`. Repozytorium zawiera dane mapy. Do uruchomienia wystarczą poniższe polecenia. Nie potrzebujesz klucza API.

```sh
git clone https://github.com/the0kan/warszawa-3d.git
cd warszawa-3d
npm ci
npm run dev
```

Otwórz adres podany przez Vite i wybierz **PL** lub **EN**. Na macOS po sklonowaniu repozytorium możesz też otworzyć plik `Start.command`. Przy pierwszym uruchomieniu skrypt zainstaluje zależności i zbuduje aplikację.

## Cztery widoki Warszawy

| **01 · Varso Tower**                                                                     | **02 · Rondo ONZ**                                                                                      |
| :--------------------------------------------------------------------------------------- | :------------------------------------------------------------------------------------------------------ |
| [![Varso Tower i tory przy Dworcu Centralnym za dnia](media/varso.jpg)](media/varso.jpg) | [![Oświetlone torowiska i jezdnie na rondzie ONZ](media/onz-lights.jpg)](media/onz-lights.jpg)          |
| **03 · PGE Narodowy**                                                                    | **04 · Za tramwajem**                                                                                   |
| [![Dach stadionu na tle Wisły i mostów](media/stadium.jpg)](media/stadium.jpg)           | [![Czerwono-żółty tramwaj w świetle latarni o zmierzchu](media/tram-lights.jpg)](media/tram-lights.jpg) |

Wszystkie ujęcia pochodzą z atlasu. Kliknij wybrany kadr, żeby zobaczyć go w pełnej rozdzielczości.

### Zimowy dzień nad Wisłą

![Przyspieszony cykl dobowy nad Warszawą widzianą z prawego brzegu Wisły, z mostem Świętokrzyskim na pierwszym planie](media/vistula.webp)

_22 grudnia 2026 · czas warszawski · 72 klatki._ Wybierz **Miejsca → Most Świętokrzyski** i przesuń suwak czasu, żeby zobaczyć, jak w mieście zapalają się światła. Data wpływa na położenie słońca i kolor roślinności. Zabudowa pozostaje taka sama.

## Pierwsza wycieczka

1. **Obejrzyj panoramę.** Wybierz **Przelot**. Trasa obejmuje 14 miejsc od Pałacu Kultury i Nauki po Pruszków. Przeciągnij mapę, żeby przejąć kontrolę nad kamerą.
2. **Podążaj za tramwajem.** Wyszukaj `Rondo ONZ`, poczekaj na załadowanie torów i wybierz ikonę tramwaju. Przeciągnięcie mapy kończy przejazd.
3. **Sprawdź połączenia.** Wpisz `M2`, żeby prześledzić przebieg drugiej linii metra. Wybierz **Strefy**, żeby zobaczyć położenie przystanków w obu strefach WTP. Wyszukaj `Pańska 3 Pruszków`, żeby przenieść się poza Warszawę.

| Czynność                   | Sterowanie                                                                                                        |
| -------------------------- | ----------------------------------------------------------------------------------------------------------------- |
| Przesuwanie i powiększanie | Przeciągnij mapę lub użyj strzałek. Zmień skalę kółkiem myszy, podwójnym kliknięciem lub klawiszami `+` i `−`.    |
| Obrót i nachylenie         | Przeciągnij z wciśniętym prawym przyciskiem myszy albo klawiszem `Shift`. Na ekranie dotykowym użyj dwóch palców. |
| Wyszukiwanie i szczegóły   | Naciśnij `/`, żeby wyszukać miejsce. Kliknij budynek, punkt na mapie lub przystanek.                              |
| Kadrowanie                 | Klawisz `H` ukrywa i przywraca interfejs. Przycisk z aparatem zapisuje widok w formacie PNG.                      |
| Powrót                     | `Esc` zamyka panel lub kończy przejazd. `Home` przywraca widok początkowy.                                        |

## Zasięg i dokładność

Zbiór regionalny zawiera **917 295 rekordów budynków i ich części**, **526 611 adresów** oraz **324 linie transportu publicznego**. Jeden budynek może mieć kilka rekordów. Najdokładniejsze pomiary obejmują centrum Warszawy.

Aplikacja symuluje ruch pojazdów i pieszych oraz oświetlenie. Granice stref są przybliżone. Przed podróżą sprawdź [oficjalną mapę WTP](https://www.wtp.waw.pl/mapy-schematy/granice-stref-biletowych/). Wyszukiwanie działa lokalnie. Aplikacja pobiera dodatkowe zdjęcia lotnicze z Geoportalu.

[Dane i dokładność modelu](DATA.md) · [Architektura i testy](DEVELOPMENT.md) · [Wyniki testów](https://github.com/the0kan/warszawa-3d/actions/workflows/ci.yml)

## Źródła

Dane mapowe © [współtwórcy OpenStreetMap](https://www.openstreetmap.org/copyright) za pośrednictwem [Geofabrik](https://download.geofabrik.de/europe/poland/mazowieckie.html). Bazy pochodne OSM są dostępne na licencji [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Modele terenu, budynki i zdjęcia lotnicze pochodzą z [GUGiK / PZGiK](https://www.geoportal.gov.pl/). Dane [ZTM Warszawa](https://www.ztm.waw.pl/pliki-do-pobrania/dane-rozkladowe/) przetworzył [Mikołaj Kuranowski](https://mkuran.pl/gtfs/).

Inspiracją był projekt [Warsaw Vibe Voxel](https://github.com/stared/warsaw-vibe-voxel). Zobacz [pełną listę źródeł](DATA.md#credits-and-reuse) i [licencje bibliotek oraz fontów](../licenses/).
