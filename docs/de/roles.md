# Rollen, Berechtigungen und Sitzungen

## So wenige Rechte wie nötig

Legen Sie unter Benutzer → Rollen eine Rolle an, weisen Sie sie einem Testkonto zu und melden Sie sich in einem separaten Browserprofil an. Änderungen gelten ab der nächsten Anfrage. Laden Sie offene Tabs neu. Prüfen Sie erlaubte und verweigerte Aktionen einschließlich Direktzugriff auf gespeicherte URLs.

| Aufgabe | Zu prüfende Berechtigungen |
| ---------------------------------- | ------------------------------------------------------------------------------------------------ |
| Eigene Entwürfe schreiben und Bilder hochladen | `content:write:own`, `media:write:own`. Erlaubt auch Lesezugriff auf andere Entwürfe und die Mediathek. |
| Kommentare moderieren | `comments:moderate` |
| Übersetzungen und SEO prüfen | `content:read`, `versions:read`, `translations:read` |
| Übersetzen und veröffentlichen | `translations:write`, `translations:publish`. Das Original wird mit `content:publish` veröffentlicht. |
| Formulare gestalten oder Anfragen bearbeiten | `forms:manage` und `leads:manage` sind getrennt. |

Prüfen Sie nach dem Speichern geerbte Rechte. Eine Rolle mit Leserecht auf andere Entwürfe isoliert keine Kunden. Verwenden Sie dafür [getrennte Websites](fleet.md). Prüfen Sie nach Updates eigene Rollen und inaktive Konten.

## Browsersitzungen

Die Konsole nutzt Sitzungscookies und den Header `X-MDHAPS-Session`. Verwenden Sie `apiFetch` im Admin-Code. Zugriff und Aktualisierung gelten standardmäßig 15 Minuten bzw. 7 Tage. Refresh-Tokens wechseln bei jeder Verwendung. Eine Passwortänderung im Profil beendet andere Sitzungen. Warten Sie bei wiederholten Anmeldefehlern das temporäre Limit ab und prüfen Sie Redis sowie erlaubte Browser-Origins.

## Integrationsschlüssel

Erstellen Sie unter `/settings/api-keys` pro Dienst einen eigenen Schlüssel mit begrenzten Rechten und Ablaufdatum. Speichern Sie den zurückgegebenen Wert in einem Geheimnisspeicher. Prüfen Sie den Schlüssel auf einer Testwebsite mit je einer erlaubten und eingeschränkten Anfrage. Widerrufen Sie ersetzte Schlüssel. Integrationsrechte können nicht alle interaktiven Rechte gewähren. Prüfen Sie nach Zugriffsänderungen `/settings/audit-log`. Siehe [API](api.md).
