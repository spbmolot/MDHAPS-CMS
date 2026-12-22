# Formulare, Anfragen und Zustellung

## Beratungsformular erstellen

1. Öffnen Sie mit `forms:manage` die Seite `/forms`. Veröffentlichen Sie in Studio mindestens eine Leistung und eine Fachkraft. Wählen Sie die Beratungsvorlage und behalten Sie `consultation` für automatische Links bei. Nutzen Sie ohne Katalog die Feedbackvorlage. Die Adresse steht nach dem Speichern fest.
2. Ordnen Sie Felder durch Ziehen oder mit Pfeilen an. Machen Sie das Telefonfeld von einer darüberliegenden Kontaktauswahl abhängig. Bei E-Mail-Auswahl soll nur das E-Mail-Feld erscheinen. Aktualisieren Sie abhängige Regeln vor dem Entfernen einer Option. Prüfen Sie Bezeichnungen, Pflichtfelder und Einwilligungstexte in jeder Zielsprache.
3. Testen Sie alle Zweige in der Vorschau. Dabei entstehen weder Aufrufe noch Anfragen. Aktivieren Sie den Empfang und speichern Sie. Senden Sie auf der öffentlichen Website eine echte Testanfrage mit erfundenen Daten. Prüfen Sie, dass verborgene Antworten fehlen.

## Anhänge und Rechte

Ein Formular erlaubt bis zu zwei Dateifelder mit je einer PDF-, JPEG- oder PNG-Datei bis 5 MiB. Bilder dürfen höchstens 25 Megapixel haben. Uploads werden mit den Websitedaten gespeichert und über den geschützten Anfrage-Endpunkt heruntergeladen. Die Dateiprüfung umfasst keinen Virenscan. Beschränken Sie den Zugriff auf Sicherungen und legen Sie Löschregeln fest.

Mitarbeitende mit `leads:manage` können Anfragen filtern, Anhänge herunterladen, Status ändern, Notizen hinzufügen, Zustellung wiederholen und Anfragen löschen. Gespeicherte Anfragen behalten übermittelte Bezeichnungen, sichtbare Felder, Sprache und Einwilligungsdetails auch bei späteren Formularänderungen.

## Kanal anbinden

| Kanal | Servereinstellungen |
| -------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| E-Mail | `FORM_SMTP_HOST`, `FORM_SMTP_PORT`, `FORM_SMTP_SECURITY`, `FORM_SMTP_USERNAME`, `FORM_SMTP_PASSWORD`, `FORM_EMAIL_FROM`, `FORM_EMAIL_TO` |
| Telegram | `FORM_TELEGRAM_BOT_TOKEN`, `FORM_TELEGRAM_CHAT_ID`                                                                                       |
| CRM      | `FORM_CRM_URL`, `FORM_CRM_TOKEN`                                                                                                         |

Konfigurieren Sie in den Servereinstellungen `FORM_ADMIN_URL` und nur die vorgesehenen Kanäle. Starten Sie die API neu und testen Sie mit einem freigegebenen Testempfänger. Prüfen Sie vor Wiederholung den Zustellverlauf. Hat ein CRM die Anfrage bestätigt, ging aber die Antwort verloren, gleichen Sie erst die Anfragekennung ab. Vergleichen Sie in den [Analysen](analytics.md) Aufrufe, Feldfortschritt und abgeschlossene Einsendungen.
