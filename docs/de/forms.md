# Formulare, Anfragen und Zustellung

## Beratungsformular erstellen

1. Öffnen Sie mit `forms:manage` die Seite `/forms`. Veröffentlichen Sie in Studio mindestens eine Leistung und eine Fachkraft. Wählen Sie die Beratungsvorlage und behalten Sie `consultation` für automatische Links bei. Nutzen Sie ohne Katalog die Feedbackvorlage. Die Adresse steht nach dem Speichern fest.
2. Ordnen Sie Felder durch Ziehen oder mit Pfeilen an. Machen Sie das Telefonfeld von einer darüberliegenden Kontaktauswahl abhängig. Bei E-Mail-Auswahl soll nur das E-Mail-Feld erscheinen. Aktualisieren Sie abhängige Regeln vor dem Entfernen einer Option. Prüfen Sie Bezeichnungen, Pflichtfelder und Einwilligungstexte in jeder Zielsprache.
3. Testen Sie alle Zweige in der Vorschau. Dabei entstehen weder Aufrufe noch Anfragen. Aktivieren Sie den Empfang und speichern Sie. Senden Sie auf der öffentlichen Website eine echte Testanfrage mit erfundenen Daten. Prüfen Sie, dass verborgene Antworten fehlen.

Beachten Sie die Warnung, bevor Sie die letzte Leistung oder Fachkraft aus dem öffentlichen Katalog nehmen. Bei einem leeren Pflichtfeld erscheint ein Hinweis. Veröffentlichen Sie ein separates Formular `contact` ohne diese Abhängigkeiten, um eine Alternative anzubieten. Laden Sie die Seite nach der erneuten Veröffentlichung der Einträge neu.

Studio zeigt die Dauer der gewählten Leistung an. Ändert sie sich zwischen Leistungsseite und Formular, sehen Besucher beide Angaben. Die Anfrage speichert die angezeigten Konditionen und Versionsnummern der gewählten Leistung. Eigene Clients senden den signierten Wert `offer.token` der gewählten Option als `offers.<key>.current` und gegebenenfalls `offer.previous.token` als `offers.<key>.previous`. Ersetzen Sie `<key>` durch den Feldschlüssel. Rufen Sie das Formular nach 24 Stunden erneut ab.

Für einen Link verwenden Sie `link_service=` ohne Wert oder `link_service=house` für eine einzelne Leistung. Lassen Sie den Parameter für das vollständige Formular weg. Ältere Themes ohne `offers` können weiterhin Anfragen senden. Für diese sind keine Konditionen gespeichert.

## Anhänge und Rechte

Ein Formular erlaubt bis zu zwei Dateifelder mit je einer PDF-, JPEG- oder PNG-Datei bis 5 MiB. Bilder dürfen höchstens 25 Megapixel haben. Uploads werden mit den Websitedaten gespeichert und über den geschützten Anfrage-Endpunkt heruntergeladen. Die Dateiprüfung umfasst keinen Virenscan. Beschränken Sie den Zugriff auf Sicherungen und legen Sie Löschregeln fest.

Mitarbeitende mit `leads:manage` können Anfragen filtern, Anhänge herunterladen, Status ändern, Notizen hinzufügen, Zustellung wiederholen und Anfragen löschen. Gespeicherte Anfragen behalten übermittelte Bezeichnungen, sichtbare Felder, Sprache und Einwilligungsdetails auch bei späteren Formularänderungen.

## Kanal anbinden

| Kanal    | Servereinstellungen                                                                                                                      |
| -------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| E-Mail   | `FORM_SMTP_HOST`, `FORM_SMTP_PORT`, `FORM_SMTP_SECURITY`, `FORM_SMTP_USERNAME`, `FORM_SMTP_PASSWORD`, `FORM_EMAIL_FROM`, `FORM_EMAIL_TO` |
| Telegram | `FORM_TELEGRAM_BOT_TOKEN`, `FORM_TELEGRAM_CHAT_ID`                                                                                       |
| CRM      | `FORM_CRM_URL`, `FORM_CRM_TOKEN`                                                                                                         |

Konfigurieren Sie in den Servereinstellungen `FORM_ADMIN_URL` und nur die vorgesehenen Kanäle. Starten Sie die API neu und testen Sie mit einem freigegebenen Testempfänger. Prüfen Sie vor Wiederholung den Zustellverlauf. Hat ein CRM die Anfrage bestätigt, ging aber die Antwort verloren, gleichen Sie erst die Anfragekennung ab. Vergleichen Sie in den [Analysen](analytics.md) Aufrufe, Feldfortschritt und abgeschlossene Einsendungen.

## Katalog und Bestätigung

Eine Anfrage liefert bis zu 50 Optionen. Die Suche berücksichtigt den veröffentlichten Titel in der Sprache des Besuchers und den Slug. Ersetzen Sie `version` durch die Formularversion. Für die Personensuche verwenden Sie `kind=specialist`. Übergeben Sie `next_cursor` unverändert als `cursor`. Bei einer neuen Suche beginnen Sie von vorn.

```http
GET /api/public/forms/consultation/options?locale=fr&kind=service&version=1&q=maison
```

Senden Sie `catalog_version=2` und die signierten Werte jeder gewählten Leistung und Fachkraft. Zeigen Sie bei `409 offer_changed` beide Fassungen aus `detail.option.offer` an. Erst nach Zustimmung senden Sie beide Signaturen und `offers.<key>.confirmed=true`. Fehlt der Vergleich, laden Sie das Formular neu. Ändert sich die Dauer nach dem Absenden von 12 auf 16 Wochen, bleiben in der Anfrage 12 Wochen stehen.

## Konditionen ans CRM übermitteln

Standardmäßig sendet `v1` Antworten ohne Anhänge. Geben Sie für `v2` die genauen Feldschlüssel an. Das Ereignis `lead.created` enthält weiterhin `id`, `locale` und `form_version`. `values` enthält nur freigegebene Antworten und `offers` die bestätigten Namen, Laufzeiten und Versionen. Bei leerer Liste entfallen beide Inhalte. Dateien, Signaturen, frühere Konditionen und interne Notizen werden ausgelassen.

```dotenv
FORM_CRM_EVENT_VERSION=v2
FORM_CRM_FIELDS=service,specialist,email
FORM_CRM_IDEMPOTENT=false
```

Der HTTPS-Empfänger muss die Anfrage und den eindeutigen `Idempotency-Key` mit dem Wert `id` in einer Transaktion speichern. Bei Wiederholung bestätigt er den Erfolg ohne neuen Eintrag. Aktivieren Sie `FORM_CRM_IDEMPOTENT=true` erst nach einem Test mit verlorener Antwort.

Standardmäßig unterbricht ein unklarer Ausgang die Zustellung mit dem Status `reconcile`. Suchen Sie die ID der Anfrage im CRM. Bestätigen Sie den Empfang bei einem Treffer. Senden Sie nur erneut, wenn die Anfrage nachweislich fehlt. Lassen Sie die Prüfung im Zweifel offen. Änderungen der Adresse oder Einstellungen können den erneuten Versand sperren.
