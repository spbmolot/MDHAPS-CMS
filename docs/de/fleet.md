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
