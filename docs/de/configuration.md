# Konfiguration und Dienstgrenzen

## Welcher Prozess liest welchen Wert?

Hinterlegen Sie API-Einstellungen in `core/api/.env` oder der Dienstumgebung. Bewahren Sie Produktionswerte außerhalb der Quellarchive auf. Starten Sie betroffene Prozesse nach Änderungen neu. Variablen mit Präfix `NEXT_PUBLIC_` sind im Browser sichtbar und können beim Build eingebettet werden. Verwenden Sie dieses Präfix nie für Zugangsdaten. Siehe [vollständige Variablenliste](routes.md).

| Prozess | Einstellungen und Prüfungen |
| ------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| API | `ENVIRONMENT`, `DEBUG`, `API_HOST`, `API_PORT`. Verwenden Sie Produktionseinstellungen ohne Debugging. Binden Sie nur an die vorgesehene Schnittstelle. |
| API-Sitzungen | `SECRET_KEY` und `JWT_SECRET_KEY`. Erzeugen Sie zwei unabhängige Zufallswerte mit je mindestens 32 Zeichen. Verwenden Sie für alle Worker dieselben Werte. Planen Sie bei Rotation eine erneute Anmeldung ein. |
| Daten | `DATABASE_URL`, `REDIS_URL`, `CONFIG_DIR`, `UPLOADS_DIR`, `BACKUPS_DIR`. Verwenden Sie einheitliche absolute Pfade in API, Zeitplaner und Wartungsaufgaben. |
| Admin-Build | `ADMIN_BASE_PATH` ist in Produktion meist `/admin`. Setzen Sie `NEXT_PUBLIC_API_URL` auf die öffentliche API-Origin oder bei gleicher Origin auf einen leeren Wert. Erstellen Sie den Build neu, sobald sich einer der beiden Werte ändert. |
| Theme-Laufzeit | `MDHAPS_API_URL` ist eine serverseitige URL einschließlich `/api` und überschreibt in der SDK-Serverkonfiguration die Build-URL. Verwenden Sie auf beiden Seiten dasselbe `REVALIDATE_SECRET` und setzen Sie `THEME_REVALIDATE_URL` in der API. |

## Lokale Verbindungsbeispiele

Das Beispiel setzt voraus, dass die API aus `core/api` läuft und Redis aus dem Repository auf Port 6381 liegt. Nutzen Sie zur Ersteinrichtung den lokalen Installer. Behalten Sie beim Upgrade vorhandene Geheimnisse bei.

```dotenv
DATABASE_URL=sqlite+aiosqlite:///../../data/mdhaps.db
REDIS_URL=redis://127.0.0.1:6381/0
CORS_ORIGINS=["http://127.0.0.1:3010","http://127.0.0.1:3011"]
ADMIN_ORIGINS=["http://127.0.0.1:3011"]
APPEARANCE_ORIGINS=["http://127.0.0.1:3010"]
THEME_REVALIDATE_URL=http://127.0.0.1:3010/api/revalidate
```

Verwenden Sie für PostgreSQL das Schema `postgresql+asyncpg` und kodieren Sie Zugangsdaten in URLs. Reservieren Sie Wartungsverbindungen. Die API-Poolgrenze ergibt sich aus der Prozesszahl mal der Summe aus `DB_POOL_SIZE` und `DB_POOL_MAX_OVERFLOW` je Prozess. Beobachten Sie `GET /api/health/operations/pool`, bevor Sie Grenzwerte anheben.

## Optionale Überwachung mit Grafana

Übergeben Sie vor dem Start des separaten Überwachungsstacks `GF_SECURITY_ADMIN_PASSWORD` per Umgebung oder unversionierter Umgebungsdatei an Docker Compose. Verwenden Sie ein eigenes Passwort. Grafana nutzt es beim Initialisieren einer neuen Datenbank. Ändern Sie das Passwort bei bestehender Installation in Grafana.

```sh
docker compose -f infra/docker/docker-compose.observability.yml up -d
docker compose -f infra/docker/docker-compose.observability.yml ps
```

Der Stack veröffentlicht seine Ports auf `127.0.0.1`. Öffnen Sie Grafana auf dem Host mit dem von Compose gemeldeten Port.

## Bereitstellung prüfen

1. Tragen Sie in `ALLOWED_HOSTS` die tatsächlichen Hostnamen ein und listen Sie vertrauenswürdige Browser-Origins mit Schema und Port auf. Nutzen Sie für Cookies einen einheitlichen Host. Akzeptieren Sie Weiterleitungen nur vom vertrauenswürdigen Proxy. Halten Sie Datenbank, Redis, Suche und Plugin-Host vom öffentlichen Netz fern.
2. Prüfen Sie `GET /api/health/live` und `GET /api/health/editorial`. Melden Sie sich an, laden Sie eine Seite neu, speichern Sie einen Entwurf und öffnen Sie die Vorschau. Ein Redis-Ausfall beeinträchtigt Aktualisierung, Widerruf und Ratenbegrenzung. Prüfen Sie den Zustand der Abhängigkeiten vor der Benutzerfreigabe.
3. Aktivieren Sie optionale [Suche](search.md), [Analysen](analytics.md), [Formulare](forms.md) und [Plugins](plugins.md) einzeln. Prüfen Sie jeweils einen echten Testvorgang und die Protokolle vor dem nächsten Dienst.
