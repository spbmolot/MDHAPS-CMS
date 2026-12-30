# MDHAPS im Überblick

**`2.0.0-rc.1` wurde noch nicht veröffentlicht. Verwenden Sie ausschließlich eine isolierte Testkopie. Bewahren Sie den bisherigen Code auf, sichern Sie die Daten und testen Sie die Rückkehr zur alten Version vor dem Update.**

[MIT](../../LICENSE) · [GitHub](https://github.com/spbmolot/MDHAPS-CMS)

**Molotilo Digital Headless CMS** verbindet eine Inhalts-API auf Basis von FastAPI mit einer Redaktionsoberfläche in Next.js und den beiden Themes Default und Studio. Betreiben Sie eine einzelne Publikation oder verwalten Sie getrennte Kundeninstallationen.

[Handbuch lesen](README.md) · [Serverinstallation](production.md) · [Release-Archive](releases.md) · [Drittanbieterhinweise](../../THIRD_PARTY_NOTICES.md)

## Lokal starten

Verwenden Sie Node.js 24.24.0, pnpm 8.15.0, Python 3.12 und für Redis Docker mit Compose. Öffnen Sie unter Windows PowerShell in einem Pfad mit großem Laufwerksbuchstaben. Prüfen Sie die Prüfsumme des lokalen Archivs und entpacken Sie es in ein neues Verzeichnis. Beginnen Sie im übergeordneten Verzeichnis. Prüfen Sie, ob `package.json` die Version `2.0.0-rc.1` angibt.

```sh
cd mdhaps-2.0.0-rc.1
node -p "require('./package.json').version"
node install.js --check
node install.js
node start.js --check
node start.js
```

Geben Sie auf Aufforderung Ihre eigene E-Mail-Adresse und Ihr Passwort für das Administratorkonto ein. Der Installer erstellt die Python-Umgebung, installiert Pakete gemäß dem Lockfile des Workspace, richtet die lokale Konfiguration ein und führt Datenbankmigrationen aus. Für `node install.js --yes`, ein bestehendes Redis oder PostgreSQL nutzen Sie die [Anleitung zur Automatisierung](installation.md). Halten Sie alle Geheimnisse aus Git heraus.

| Dienst                             | Lokale Adresse                                    |
| ---------------------------------- | ------------------------------------------------- |
| Verwaltung                         | [http://127.0.0.1:3011](http://127.0.0.1:3011)    |
| Standard-Theme                     | [http://127.0.0.1:3010](http://127.0.0.1:3010)    |
| API-Zustand                        | [Statusprüfung](http://127.0.0.1:8020/api/health) |
| Interaktive API in der Entwicklung | [OpenAPI](http://127.0.0.1:8020/docs)             |

## Erste Schritte

- [Veröffentlichen Sie Ihre erste Seite](first-site.md), erstellen Sie Layouts im [visuellen Editor](visual-editor.md) und prüfen Sie [Übersetzungen](translations.md).
- Ergänzen Sie [Formulare](forms.md), [Suche](search.md) und [Analysen](analytics.md). Die Suche benötigt Meilisearch, die Analyse ClickHouse.
- Prüfen Sie [Links und SEO](seo.md), [übertragen Sie Inhalte](transfer.md) und verwalten Sie [Kundenwebsites](fleet.md).
- Binden Sie einen [Headless-Client](api.md) an, erstellen Sie [Themes](themes.md) und ergänzen Sie [Plugins](plugins.md).

## Build und Prüfung

Arbeiten Sie in einer Arbeitskopie mit installierten Abhängigkeiten. Python 3.12 muss über PATH erreichbar sein. `pnpm docs:build` erstellt das durchsuchbare Offline-Handbuch unter `dist/docs/index.html`. Das Quellarchiv entsteht aus den in `HEAD` eingecheckten Dateien.

```sh
pnpm lint
pnpm type-check
pnpm test
pnpm build
pnpm docs:build
pnpm credits:check
pnpm release:build
pnpm release:verify
```

## Auf MDHAPS 2.0.0-rc.1 aktualisieren

Für den Wechsel von `1.3.1` auf `2.0.0-rc.1` ist die Migration `032` erforderlich. Aktualisieren Sie API, Verwaltung und aktives Theme zusammen. Der Vergleich von Übersetzungen in PostgreSQL ändert sich. Bestehende Seiten bleiben bei der Migration unverändert. Siehe [Übersetzungen prüfen](translations.md).

Beim Wechsel von 1.9.1 oder `2.0.0-beta.2` aktualisieren Sie die Datenbank von `031` auf `032`. Die mitgelieferten Themes Default und Studio geben für CMS und API den Bereich `>=1.8.0 <2.1.0` an. Für die Kompatibilitätsprüfung gilt der Vertrag `2.0.0`. Wiederholen Sie die [Vorabprüfung](releases.md) für eigene Themes und Plugins.

Der Zweig `maintenance/1.9` enthält die Übergangsversion `1.9.1` mit Dateiprüfung der Sicherung und Datenbankrevision `031`. Bewahren Sie den Code zusammen mit der Sicherung auf. Bei einem Wechsel von `2.0.0-beta.3` bleibt die Revision `032` erhalten. Stellen Sie beim Zurücksetzen den passenden Code und die Daten gemeinsam wieder her.

Testen Sie den Kandidaten auf isolierten Kopien. Für die stabile Version 2.0 sind die Zustimmung aller Betreiber und 30 Beobachtungstage je Projekt nötig. Prüfen Sie Anfragen und CRM bei einem Dienstleister, Freigabe und Veröffentlichung in einer Redaktion sowie Import und Suche in einem Katalog. Klären Sie Datenverluste und Abweichungen und beheben Sie kritische Fehler vor der Freigabe. Die Unterstützungsdauer für 1.x steht noch aus.

Erstellen Sie vor dem Update einer bestehenden Website [eine Sicherung und testen Sie die Wiederherstellung](recovery.md). Verwenden Sie beim [Serverupdate](production.md) API, Verwaltungsoberfläche und aktives Theme aus derselben Version. Beim Wechsel von `1.0.1` auf `1.2.0` wechselt die Datenbank von Revision `027` auf `028`. Eine neue Tabelle ordnet Entwürfe ihren Quellen zu. Bei einer Rückkehr zum früheren Schema gehen diese Zuordnungen verloren. Entwürfe und hochgeladene Dateien bleiben erhalten.

Beim Wechsel von `1.2.0` auf `1.3.1` bleibt die Datenbank auf Revision `028`. Aktualisieren Sie die API-Abhängigkeiten aus `core/api/requirements.txt`, um `dnspython` zu installieren. Eigene Importprogramme müssen für Vorschau und Import `rights: true` senden. Fügen Sie beim Erstellen der Entwürfe nach der Prüfung `confirm: true` hinzu.

Probieren Sie im [visuellen Editor](visual-editor.md) ein Seitenpaket aus. Gespeicherte globale Stile gelten sofort für das gesamte Theme. Im [Importassistenten](transfer.md) prüfen Sie Adressen und erstellen Entwürfe, die Sie anschließend separat veröffentlichen können.

## Community und Lizenzierung

Unter der [MIT-Lizenz](../../LICENSE) ist MDHAPS auch kommerziell kostenlos nutzbar. Bewahren Sie bei Weitergabe von Kopien oder wesentlichen Teilen den Urheberrechts- und Lizenzvermerk. Für Abhängigkeiten gelten deren eigene Bedingungen. Siehe [Urhebernachweise und Quellrepositorys](../../THIRD_PARTY_NOTICES.md).

[Mitwirken](contributing.md) · [Sicherheitsproblem vertraulich melden](security.md) · [Handbuch übersetzen](localization.md)
