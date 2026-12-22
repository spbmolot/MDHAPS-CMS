# Lizenzierung und Urhebernachweise

## MDHAPS nutzen

Das MDHAPS Team veröffentlicht Software und Dokumentation unter der [MIT-Lizenz](../../LICENSE). Sie dürfen das Projekt kostenlos nutzen, ändern, für Kunden bereitstellen und Produkte mit MDHAPS verkaufen. Bewahren Sie Urheberrechts- und Erlaubnisvermerke in allen Kopien oder wesentlichen Teilen auf. Am einfachsten geben Sie die vollständige Datei `LICENSE` weiter. Der [MIT-Text der OSI](https://opensource.org/license/mit) erläutert Erlaubnis und Gewährleistungsausschluss.

Eine öffentliche Nennung in der Fußzeile ist unter MIT freiwillig. Wenn Sie das Projekt nennen möchten, verlinken Sie [MDHAPS auf GitHub](https://github.com/spbmolot/MDHAPS-CMS). Auch nach Änderungen der Fußzeile muss die Lizenz bei weitergegebenen Kopien enthalten sein. Prüfen Sie eigene Inhalte, Drittanbieter-Plugins und Medien separat.

## Beigaben zum Quellcode

Die [Drittanbieterhinweise](../../THIRD_PARTY_NOTICES.md) verlinken die Originalprojekte der festgeschriebenen npm-Pakete, Python-Anforderungen und in Compose deklarierten Dienste. Deren Lizenzen gelten separat. Das Quellarchiv enthält folgende Hinweise zur Oberfläche.

- [Inter](https://github.com/rsms/inter) stammt von [Fontsource](https://github.com/fontsource/font-files). Bewahren Sie den Autorenvermerk und die [SIL Open Font License](../../licenses/inter-OFL.txt) mit den Schriftdateien auf.
- [Lucide](https://github.com/lucide-icons/lucide) enthält von [Feather](https://github.com/feathericons/feather) abgeleitete Symbole. Erhalten Sie [beide Hinweise](../../licenses/lucide-react.txt) bei der Weitergabe der Symbole.
- [Tiptap](https://github.com/ueberdosis/tiptap) liefert den Editor. Der [MIT-Hinweis](../../licenses/tiptap.txt) stammt aus der vom Paket verwendeten Originalrevision.

Das Quellarchiv enthält keine installierten Abhängigkeiten, Container-Images, externen Modelle oder Websiteinhalte. Das Inventar umfasst optionale Plattformen und Entwicklungswerkzeuge. Python-Anforderungen beschreiben direkte Abhängigkeiten. Der genaue Umfang transitiver Abhängigkeiten hängt von der Build-Umgebung ab.

Unter Windows ist [Memurai Developer](https://docs.memurai.com/en/config-license) nur für Entwicklung und Tests lizenziert und schaltet nach zehn Tagen Dauerbetrieb ab. Wählen Sie für den Produktivbetrieb einen separat bereitgestellten Redis-Server oder einen passend lizenzierten kompatiblen Dienst. Prüfen Sie die Softwarebedingungen der tatsächlich eingesetzten Serverdistribution.

## Hinweise prüfen und aktualisieren

Führen Sie die folgenden Befehle im Projektstamm mit Python 3.12 aus. Die Prüfung funktioniert in einem sauberen Klon offline.

```bash
python tools/credits/generate.py --check
python -m unittest discover -s tools/credits
```

1. Prüfen Sie nach Änderungen an Abhängigkeiten gemeldete Ergänzungen und Entfernungen. Kontrollieren Sie genaue Paketversion, Repository-Inhaber und Lizenzdateien im veröffentlichten Artefakt. Nutzen Sie Paketmetadaten, die [npm-Registry](https://www.npmjs.com/) oder [PyPI](https://pypi.org/). Bewahren Sie Originalhinweise zu Unterkomponenten auf.
2. Aktualisieren Sie `tools/credits/upstream.tsv` mit geprüfter Version oder Abhängigkeitsanforderung, Lizenz und kanonischer Repository-URL. Weisen Sie fehlenden oder mehrdeutigen Einträgen keine MIT-Lizenz zu. Vergleichen Sie bei geänderten Oberflächenressourcen den neuen Text unter `licenses/` mit dem Originalrelease und aktualisieren Sie `ASSETS` in `tools/credits/generate.py`. Die SHA-256-Prüfsummen beziehen sich auf UTF-8-Text mit LF-Zeilenenden.
3. Erstellen Sie den Index neu, prüfen Sie die Unterschiede und übernehmen Sie alle Aktualisierungen in derselben Änderung.

```bash
python tools/credits/generate.py
python tools/credits/generate.py --check
git diff -- THIRD_PARTY_NOTICES.md tools/credits licenses
```

## Build verteilen

Verwenden Sie eine saubere Arbeitskopie mit festgeschriebener pnpm-Installation und einer eigenen virtuellen Umgebung mit den Abhängigkeiten der Zielplattform. Geben Sie ein neues Ausgabeverzeichnis an.

```bash
python tools/credits/generate.py --bundle dist/credits
```

1. Prüfen Sie `inventory.json`. Das Hilfsprogramm kopiert verfügbare npm-Hinweise auf oberster Ebene und Lizenzdateien von Python-Distributionen einschließlich installierter transitiver Pakete. Es berücksichtigt jede Distribution der aktiven Umgebung. Vergleichen Sie das Ergebnis mit den tatsächlich ausgelieferten Dateien.
2. Klären Sie jeden Eintrag in `missing_texts` anhand des jeweiligen Originalreleases. Prüfen Sie kompilierte Chunks, verschachtelte oder mitgelieferte Fremdquellen, native Bibliotheken und generierte Ressourcen separat. Ein erfolgreicher Befehl bestätigt die abgeschlossene Erfassung. Er bescheinigt keine Rechtskonformität.
3. Legen Sie relevante Lizenztexte, Urheberrechts- und Herkunftshinweise sowie erforderliche Quellcode- oder Änderungsangaben bei. Siehe [Apache 2.0, Abschnitt 4 zur Weitergabe](https://www.apache.org/licenses/LICENSE-2.0). Prüfen Sie tatsächlich verwendete Dienstversionen gesondert, insbesondere die [Redis-Versionsmatrix](https://redis.io/legal/licenses/) und die [Grafana-Lizenz](https://github.com/grafana/grafana/blob/v10.2.2/LICENSE). Dokumentieren Sie vor Weitergabe die Image-Digests.
