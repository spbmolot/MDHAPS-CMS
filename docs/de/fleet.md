# Kundenwebsites verwalten

## Kundenumgebungen trennen

Setzen Sie `FLEET_DIR` nur an der Agentur-API. Nutzen Sie einen absoluten, zugriffsgeschützten Verzeichnispfad außerhalb von Arbeitskopie und öffentlichen Uploads. Starten Sie die API neu. Eine einzige Agenturinstallation verwaltet das Register. Trennen Sie je Kunde Datenbank, Geheimnisse, Uploads, Ports, Redis- und Suchinstanz. Suchindexnamen können auf mehreren Websites gleich sein.

1. Öffnen Sie `/sites` als `admin` oder `super_admin` mit `users:manage` und `settings:manage`. Legen Sie unter Branding Agenturname, Akzentfarbe und optionales Logo fest. Kundendesign und persönliche Einstellungen bleiben unabhängig.
2. Wählen Sie die Magazin- oder Studio-Vorlage. Vergeben Sie einen eindeutigen Projektcode wie `forma-studio`. Prüfen Sie die generierten Ports in `sites/forma-studio/instance.json` und rufen Sie die ersten Zugangsdaten vertraulich aus `private/forma-studio.json` im Register ab. Ändern Sie beim ersten Anmelden das Passwort.
3. Bereiten Sie eine isolierte Redis-Instanz vor. Das PowerShell-Beispiel setzt eine vorbereitete lokale Instanz auf Port 6388 und eine neue Website im angegebenen Verzeichnis voraus. Warten Sie auf die Bereitschaftsmeldung und prüfen Sie die Website über die Konsole.

```powershell
$env:FLEET_DIR = 'D:\MDHAPS-Agency'
$site = Join-Path $env:FLEET_DIR 'sites/forma-studio'
$env:SITE_REDIS_URL = 'redis://127.0.0.1:6388/0'
$py = '.\.venv\Scripts\python.exe'
& $py deploy/installers/fleet_site.py prepare --site $site
& $py deploy/installers/fleet_site.py run --site $site --redis-url $env:SITE_REDIS_URL
```

## Delegation und Betrieb

Erstellen Sie unter Zugriff ein Konto. Wählen Sie den Kunden und speichern Sie die Zuordnung. Die Rolle `fleet_client` zeigt Übersichten zugewiesener Websites. Inhalte zu bearbeiten erfordert eine eigene Rolle auf der jeweiligen Website. Melden Sie sich als eingeschränkter Kunde an und prüfen Sie, ob andere Websites, Sicherungen und Betreiberaktionen gesperrt sind.

Prüfen Sie mit Alle prüfen Dienststatus, Versionen, letzte Sicherung und Vorgangsverlauf. Sichern Sie die Website vor Updates von CMS, Theme oder Plugins und prüfen Sie danach das Ergebnis. Ein Domaineintrag belegt kein Eigentum. Richten Sie für den öffentlichen Start DNS, Produktionsprozesse und TLS ein. Prüfen Sie das Proxy-Fragment und wenden Sie es nach jeder Domainänderung an. Der lokale Launcher dient der Entwicklung. Siehe [Serverinstallation](production.md) und [Wiederherstellung](recovery.md).

## Mehrere Websites aktualisieren

Legen Sie mit `FLEET_RELEASE_DIR` das Verzeichnis einer geprüften Version fest. Prüfen Sie die Websites und wählen Sie eine bis zehn in der gewünschten Reihenfolge aus. Zuerst wird eine Website aktualisiert, dann bis zu drei, zuletzt bis zu sechs. Bestätigen Sie jede weitere Gruppe. Die Websites werden einzeln aktualisiert. Ändern sich die Dateien der Version oder schlägt eine Prüfung fehl, stoppt der Vorgang vor der nächsten Website.

Die Karte zeigt CMS-Version, Domain, Zertifikat und verfügbare Aktionen. Verwenden Sie für SQLite `data/site.db`. Richten Sie für PostgreSQL eine eigene Datenbank und Rolle ein, setzen Sie `DATABASE_URL` in `core/api/.env` mit dem Präfix `postgresql+asyncpg://` und installieren Sie die PostgreSQL-Clientprogramme. Bei geänderten PostgreSQL-Migrationen aktualisieren Sie das Schema separat in einem Wartungsfenster. Fleet stoppt vor dem Austausch des Codes.

Vor jedem Update in einer Gruppe sichert Fleet die jeweilige Website und testet die Wiederherstellung. Der Test lässt sich separat starten. Er prüft Datenbank, Medien, Einstellungen, Importzuordnungen, Suche, Anmeldung, Testveröffentlichung und Formularversand. Fleet speichert Zeitpunkt und Dauer des letzten erfolgreichen Tests sowie das Alter der Sicherung bei Testbeginn. Dieses Alter zeigt den möglichen Zeitraum eines Datenverlusts. Standardmäßig läuft der Test in einem eigenen Prozess mit temporärer Datenbank. Bei aktiver Suche benötigt der Testserver `meilisearch`.

Für einen Test auf einem anderen Server geben Sie in `FLEET_RECOVERY_RUNNER` den absoluten Pfad zu einem vertrauenswürdigen Programm an. Es überträgt das Archiv über einen sicheren Kanal zur Standardeingabe des ersten Befehls unten und gibt nur dessen JSON zurück. Das Archiv enthält Zugangsdaten. Öffentliche Domains benötigen eine unabhängige Prüfung. Setzen Sie `FLEET_PROBE_RUNNER` auf ein Programm, das den zweiten Befehl ebenso aus einem externen Netz aufruft. Ersetzen Sie die Domain durch Ihre eigene. Geprüft werden HTTPS, Startseite, API-Bereitschaft und Version. Nach 15 Minuten ist das Ergebnis veraltet.

```bash
python -I deploy/installers/fleet_recovery.py
python -I deploy/installers/fleet_probe.py --allow www.example.org
```

Führen Sie die Wiederherstellung unter einem eigenen Konto ohne Administratorrechte aus. PostgreSQL benötigt auf dem Testserver die Serverprogramme. Behalten Sie die Standardverzeichnisse und eigene Schlüssel je Website bei. Speichern Sie die Zertifikatskette einer Domain auch bei automatischer Ausstellung in `tls/fullchain.pem`. Prüfen Sie nach einem Prozessabbruch vor dem Neustart die letzte Website manuell.

Wenn ein Neustart nötig ist, bauen Sie die aktualisierte Website neu, starten Sie sie und setzen Sie die Prüfung fort. Haben sich seit der Sicherung Anfragen geändert, sichern Sie diese, gleichen Sie sie mit der Kopie ab, bestätigen Sie den Abgleich auf der Karte und starten Sie eine neue Gruppe. Ein Abbruch behält abgeschlossene Änderungen bei. Fleet spielt keine alte Datenbank automatisch zurück.
