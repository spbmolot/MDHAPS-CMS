# Handbuch übersetzen und veröffentlichen

## Verbindliche Grundlage

`docs/manual.json` listet die Kapitelkennungen in Lesereihenfolge und die zehn registrierten Sprachen. `en` und `ru` sind veröffentlicht. Arabisch (`ar`) läuft von rechts nach links. Weitere veröffentlichte Sprachen sind `de`, `es`, `fr`, `hi`, `ja`, `pt` und `zh`. Neue Sprachen hier betreffen nur das Handbuch. Für Anwendungsübersetzungen und CMS-Inhalte gelten eigene Abläufe.

Bearbeiten Sie die UTF-8-Markdown-Datei in jedem veröffentlichten Sprachordner. Behalten Sie Dateinamen, Überschriftenhierarchie, Listen, Tabellenmaße, eingebettete Kennungen, Codeblöcke und relative Links bei. Übersetzen Sie Texte und Linkbeschriftungen. Befehle müssen ausführbar bleiben, Beispiele frei von Zugangsdaten. Registrieren Sie neue Seitennamen im Manifest und ergänzen Sie sie in `README.md` jeder Sprache.

## Weitere Sprache vorbereiten

Tragen Sie zuerst einen freien zweistelligen Sprachcode, Namen, Schreibrichtung und Navigationsbeschriftungen im Manifest ein. Das Beispiel setzt voraus, dass Italienisch (`it`) registriert und noch unveröffentlicht ist. Erstellen Sie im Projektstamm mit diesem Befehl einen Entwurf aus der englischen Fassung. Er überschreibt keine vorhandene Übersetzung.

```sh
python tools/docs.py init it
```

1. Übersetzen Sie alle Kapitel in `docs/it` einschließlich Inhaltsverzeichnis. Entfernen Sie die Entwurfsmarkierung erst nach Prüfung der jeweiligen Seite. Ändern Sie keine URLs, Buchstaben in Kennungen oder Dateipfade. Testen Sie auf einem Smartphone Formulare, gemischte Schreibrichtungen, Tabellenscrollen und das Kopieren von Code.
2. Prüfen Sie in `navigation` die sechs Beschriftungen der Sprache in Verwendungsreihenfolge. Sie betreffen Suchfeld, Beispielabfrage, leere Ergebnisse, Links zum vorigen und nächsten Kapitel und Drittanbieterhinweise. Ergänzen Sie die Sprache unter `published` im Manifest. Erst dann erscheint der Ordner in der Offline-Sprachauswahl. Lassen Sie Anweisungen, Einschränkungen, Warnungen und Zahlenwerte von einer Person mit guten Kenntnissen beider Sprachen vergleichen. Strukturprüfungen können die Übersetzungsqualität nicht beurteilen.
3. Aktivieren Sie bei Änderungen an API-Routen oder Einstellungen die virtuelle API-Umgebung und generieren Sie `routes.md` neu. Der Generator erstellt die Referenz für jede veröffentlichte Sprache. Ergänzen Sie vor Veröffentlichung einer neuen Sprache übersetzte Überschriften und Beschreibungen in `tools/reference.py`. Prüfen Sie vor dem Zusammenführen neue Kennungen in allen Sprachen.

```sh
python tools/reference.py
python tools/reference.py --check
python tools/docs.py check
python -m unittest discover -s tools/docs_tests
pnpm docs:build
```

## Veröffentlichen und prüfen

Öffnen Sie `dist/docs/index.html` ohne Netzwerkverbindung. Suchen Sie einen API-Endpunkt, wechseln Sie die Sprache der Seite und folgen Sie dem Link zum nächsten Kapitel. Testen Sie Dunkelmodus und Tastaturnavigation. Der [Release-Ablauf](releases.md) paketiert das Handbuch separat. Halten Sie auch Projektübersicht, Sicherheitsrichtlinie und Beitragsleitfäden im Projektstamm synchron.
