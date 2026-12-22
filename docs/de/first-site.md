# Erste Seite veröffentlichen

## Installation prüfen

1. Schließen Sie die [Installation](installation.md) ab und starten Sie alle drei Prozesse. Melden Sie sich mit dem angelegten Administratorkonto an der [Konsole](http://127.0.0.1:3011) an. Auf Servern ist sie meist unter `/admin` erreichbar. Alle weiteren Pfade im Handbuch beziehen sich auf die Konsole.
2. Tragen Sie unter Einstellungen den Websitenamen, die kanonische öffentliche URL und die Kontaktdaten ein. Testen Sie Links mit der tatsächlichen öffentlichen Origin. Prüfen Sie vor dem Anlegen von Inhalten das aktive Theme. Default und Studio stellen unterschiedliche Anforderungen an Inhalte und Blöcke.
3. Öffnen Sie `/settings/locales`. Prüfen Sie die aktiven Sprachen und die Standardsprache für neue Inhalte. Oberflächensprache, Farbe sowie heller oder dunkler Modus sind im Profil gespeichert. Ein Wechsel der Oberflächensprache übersetzt keine Artikel.

## Testseite anlegen

Wählen Sie unter Inhalte den Seitentyp, legen Sie einen Eintrag an und vergeben Sie eine eindeutige Adresse wie `about-team`. Ergänzen Sie Titel und kurze Einleitung. Füllen Sie die Pflichtfelder aus und speichern Sie den Entwurf. Fehlt der Typ, prüfen Sie das Schema unter `/settings/content-types` und die [Theme-Vorgaben](themes.md).

Prüfen Sie die Vorschau aus Redaktionssicht und das mobile Layout. Öffnen Sie die normale öffentliche URL in einem privaten Fenster ohne Vorschau-Token. Eine neue unveröffentlichte Seite muss privat bleiben. Veröffentlichen Sie mit entsprechender Berechtigung sofort oder nutzen Sie die [redaktionelle Prüfung](content.md). Folgen Sie dem Link im Theme zur veröffentlichten Seite und prüfen Sie Titel und Sprache.

## Abnahme

- Laden Sie die Seite anonym neu. Erscheint noch die alte Version, prüfen Sie die Cache-Invalidierung des Themes und die [Fehlerbehebung](troubleshooting.md).
- Legen Sie eine [Übersetzung](translations.md) an, wechseln Sie auf der öffentlichen Website die Sprache und erstellen Sie den [SEO-Bericht](seo.md).
- Melden Sie sich mit einem eingeschränkten Konto an. Prüfen Sie, ob nur die zugewiesenen Aktionen verfügbar sind. Richten Sie [Datensicherungen](recovery.md) ein, bevor Sie das Team einladen.
