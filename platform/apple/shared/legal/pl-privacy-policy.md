# unpolar R1 — Polityka prywatności

**Wersja umowy:** `r1-2026-12-31` (wersja dokumentu `1.0`)
**Twórca i kontakt:** Maciej Bajor, Polska — `maciekbajor@gmail.com`

## 1. Twórca i brak zbierania danych

Twórcą unpolar jest Maciej Bajor (Polska). W sprawach prywatności skontaktuj się pod adresem `maciekbajor@gmail.com`.

To wydanie R1 nie zbiera żadnych danych użytkownika i nie ma płatnych funkcji, konta ani subskrypcji. Twórca nie otrzymuje żadnych danych wynikających z korzystania z unpolar: żadne dane konta, analityka, telemetria, identyfikatory reklamowe, raporty awarii z treścią ani dane o przeglądaniu nie opuszczają Twojego urządzenia. unpolar nigdy nie synchronizuje się przez iCloud i nigdy nie prowadzi subskrypcji ani zbierania danych w tle. Brak śledzenia, reklam i sprzedaży danych. Deklaracja App Privacy dla tego wydania R1 to **Dane nie są gromadzone** (*Data Not Collected*).

## 2. Co unpolar czyta i przetwarza lokalnie na urządzeniu

Po zaakceptowaniu tej umowy i zezwoleniu rozszerzeniu Safari unpolar uruchamia lokalną klasyfikację uczenia maszynowego wyłącznie na Twoim urządzeniu:

- **Tylko aktywne obsługiwane strony:** unpolar czyta treść wpisów wyłącznie na aktywnych obsługiwanych stronach — domyślnych adapterach `X` i `Instagram` (które możesz usunąć lub przywrócić w dowolnym momencie) oraz na dowolnym deklaratywnym dokumencie strony JSON wklejonym przez Ciebie do aplikacji — gdy są włączone i mają dostęp w Safari. Każda obsługiwana strona, w tym dodana przez aktualizację, jest włączona, dopóki jej nie wyłączysz, a wyłączona strona pozostaje wyłączona. Lista aktywnych stron i zakres czytanych danych są zawsze widoczne w aplikacji.
- **Okno tekstu wyłącznie w pamięci:** Dla każdego wpisu na aktywnej stronie unpolar odczytuje tylko początkowy fragment treści wpisu do ustalonego limitu znaków i przetwarza go wyłącznie w pamięci operacyjnej urządzenia. Żadne przeglądane treści nie są zapisywane i nic nie opuszcza urządzenia.
- **Brak aktywnego filtra:** Na stronie bez aktywnego filtra unpolar niczego nie przyciemnia.

## 3. Dane przechowywane wyłącznie na tym urządzeniu

Strony, filtry i wszystkie pozostałe ustawienia pozostają na urządzeniu, na którym zostały ustawione, i nigdy nie synchronizują się przez iCloud:

- **Wrażliwa konfiguracja lokalna:** Filtry, które piszesz, mogą ujawniać Twoje poglądy polityczne i są traktowane jako dane szczególnej kategorii (art. 9 RODO). Wraz z przełącznikami stron, wklejonymi przez Ciebie dokumentami stron, ustawieniami inferencji, zapisem zgody oraz zbiorczymi lokalnymi licznikami strojenia wydajności (niezawierającymi żadnych treści przeglądania, domen, nazw filtrów ani znaczników czasu) są przechowywane wyłącznie w kontenerze App Group tego urządzenia.
- **Ochrona urządzenia i kopie zapasowe:** Wszystkie wrażliwe pliki lokalne są wyłączone z iCloud Backup oraz kopii zapasowych komputera (`isExcludedFromBackup`). Na iPhonie i iPadzie wrażliwe pliki korzystają z iOS Data Protection `complete` (odczyt tylko przy odblokowanym urządzeniu). Na Macu szyfrowanie dysku zależy od FileVault, który chroni pliki wyłącznie wtedy, gdy FileVault jest włączony; unpolar nie może wymusić włączenia FileVault.

## 4. Wycofanie zgody i usuwanie danych lokalnych

- **Wycofanie umowy:** Możesz wycofać tę umowę w dowolnym momencie w Ustawieniach. Wycofanie natychmiast cofa autoryzację lokalnego filtrowania, więc kolejne żądania rozszerzenia Safari odmawiają czytania i filtrowania; już przyciemnione otwarte strony w Safari odsłonią się po powrocie Safari na pierwszy plan, odzyskaniu fokusu lub odświeżeniu widoczności. Wycofanie nie usuwa po cichu zapisanych filtrów ani ustawień.
- **Usuwanie danych lokalnych:** Możesz usunąć wszystkie lokalne filtry, wybory stron, wklejone dokumenty stron, ustawienia i lokalne liczniki strojenia na tym urządzeniu za pomocą dedykowanej funkcji lokalnego resetu w Ustawieniach. Na iPhonie i iPadzie usunięcie aplikacji usuwa również jej lokalny kontener App Group; na Macu przeniesienie aplikacji do Kosza usuwa pakiet aplikacji, ale nie usuwa automatycznie osobnego kontenera App Group, dlatego przed usunięciem aplikacji na Macu użyj lokalnego resetu w Ustawieniach.

## 5. Twoje prawa i zmiany polityki

Ponieważ twórca nie otrzymuje ani nie przechowuje żadnych danych osobowych z korzystania z unpolar R1, cała lokalna konfiguracja pozostaje bezpośrednio pod Twoją kontrolą na urządzeniu. Zachowujesz wszystkie prawa przysługujące na mocy RODO i obowiązującego prawa ochrony prywatności; w razie pytań napisz na `maciekbajor@gmail.com`.

Jeśli ta Polityka prywatności zmieni się w przyszłej wersji, unpolar wyświetli zaktualizowaną umowę przy kolejnym uruchomieniu i wstrzyma czytanie oraz filtrowanie do czasu jej ponownego zaakceptowania.
