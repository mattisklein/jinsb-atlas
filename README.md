# <img src="icons/atlas.png" alt="" width="44"> Atlas für JinSB

Eine deutschsprachige Sammelquelle für JinSB mit direkten Verweisen auf die Paketdateien der jeweiligen Anbieter.

## In JinSB hinzufügen

Kopiere diese Adresse in **Sources → +**. Ziehe die Liste zum Aktualisieren nach unten.

```text
https://raw.githubusercontent.com/mattisklein/jinsb-atlas/main/repo.json
```

[Versionscheck für JinSB](https://mattisklein.github.io/jinsb-atlas/) · [Angebundene Kataloge](sources.txt) · [Weitere Pakete direkt aus ihren Quellen](DIREKT.md) · [Letzte Synchronisierungen](../../actions/workflows/atlas.yml)

## Namen und Kategorien

Atlas verwendet englische Paketnamen und [englische Kategorien](sections.json). Die Beschreibungen bleiben deutsch. Gibt es einen englischen Originalnamen, hat er Vorrang. Für Pakete ohne belegbaren englischen Titel verwendet Atlas einen kurzen englischen Anzeigenamen. Die Zuordnung erfolgt über die Paket-ID und bleibt beim Aktualisieren erhalten.

## Welche Variante passt?

Suche nach dem Namen oder der Funktion. Die deutschen Kurztexte nennen bei ähnlichen Tweaks die Zahl und Beispiele für Alternativen. Bei AppData unterscheiden sich etwa die Aktionen für den Cache, den Datenordner und die App-Kennzeichen. Mehrere Varianten können sich gegenseitig stören. Teste zunächst eine.

Die Ähnlichkeit wird aus Paketnamen, Kennungen, Ziel-Apps und Beschreibungen geschätzt. Jede Paket-ID kommt nur einmal vor. Ein Katalog mit einer anderen Sprache oder einer höheren Versionsnummer kann die bisherige Quelle nicht automatisch ersetzen. Die eigene Quelle hat bei eigenen IDs immer Vorrang. Die Adresse im Feld `origin` zeigt, welcher Katalog für die jeweilige ID maßgeblich ist. Das kann auch eine Sammlung sein.

## Aktualisierungen

- GitHub Actions fragt die aktiven Anbieter planmäßig alle fünf Minuten ab. GitHub kann Läufe und öffentliche Dateien verzögert bereitstellen. Auf dem Gerät gelten die Aktualisierungsregeln von JinSB.
- Alle sechs Stunden kommen die weiteren Quellen und eine GitHub-Suche hinzu. [Neue Kandidaten](pending.json) erhalten vor Aufnahme einen englischen Namen, eine Kategorie und einen deutschen Funktionstext. Neue Quellen und Beschreibungen in [intake.json](intake.json) lösen einen vollständigen Abgleich aus.
- [history.json](history.json) führt neue Paket-IDs und erstmals verwendete Kataloge nach dem ersten Aufbau auf. Versionswechsel erzeugen keinen Neuzugang.
- Pakete mit demselben Versionsstand werden nicht unbemerkt ausgetauscht. Ein Update mit geändertem App-Ziel oder anderer Geräteklasse wird zurückgehalten. Bei einem Ausfall bleibt der bisherige Eintrag erhalten. Ein erfolgreich geladener Katalog kann ein Paket zurückziehen.

## Herkunft und Grenzen

Atlas enthält Metadaten und Links. Die fremden Skripte werden beim Abgleich weder ausgeführt noch neu veröffentlicht. Das Programm prüft vor der Aufnahme die Datei, Kennung, Version, Zielangaben und vorhandene SHA-256-Prüfsumme. Es trägt bei jeder akzeptierten Datei die Prüfsumme der heruntergeladenen Bytes ein. Ein Hash bestätigt den Dateistand. Er sagt nichts darüber aus, ob der Code vertrauenswürdig ist. Apps und Geräte können sich unterschiedlich verhalten.

JinSB lädt Originaldateien und verfügbare Icons direkt vom jeweiligen Anbieter. Fehlt ein abrufbares Bild, steht ein eigenes Symbol für den jeweiligen Bereich bereit. Die deutschen Beschreibungen gelten für die Ansicht der Quelle. Nach der Installation kann JinSB Namen, Texte und Einstellungen aus der Originaldatei anzeigen. Bei einem bereits aus einer anderen Quelle installierten Paket sucht JinSB Updates in dieser bisherigen Quelle.

Kataloge, die den Code nur im Index enthalten, haben keine separat verlinkbare Datei. Eine Auswahl ist mit deutscher Erklärung im [Direktverzeichnis](DIREKT.md) aufgeführt. Nicht aufgenommen werden unter anderem defekte Downloads, zurückgezogene Versionen, reine Diagnosepakete und Pakete mit problematischen Eingriffen.

## Pflege

Die redaktionellen Zuordnungen stehen in [english.json](english.json). Für eine neue ID enthält [intake.json](intake.json) unter `english` ein Paar aus englischem Titel und Kategorie und unter `de` den deutschen Text. Solange eine der Angaben fehlt, bleibt der Eintrag in der Warteliste. Die Katalogansicht übernimmt die Bezeichnungen auch für ähnliche Pakete und die Liste der Neuzugänge.

Python 3.11 oder neuer genügt. Die Tests laufen mit `python3 -m unittest`. Der reguläre Abgleich verwendet `python3 sync.py`, der vollständige Abgleich `python3 sync.py --full --discover`. Die Tests prüfen unter anderem den Schutz der Paketzuordnung, Versionswechsel, die URL-Regeln und die Trennung von Neuzugängen und Updates.

[JinSB](https://github.com/34306/jinsb) · [Laden und Aktualisieren von Quellen](https://github.com/34306/jinsb/blob/main/jinsb/Sources.m) · [Zeitsteuerung bei GitHub Actions](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)
