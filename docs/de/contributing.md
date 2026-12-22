# An MDHAPS mitwirken

## Änderung vorschlagen

Beschreiben Sie das Problem aus Nutzersicht, das erwartete Ergebnis und die Möglichkeiten zur Prüfung. Beachten Sie bei vertraulichen Meldungen die [Sicherheitsrichtlinie](security.md). Diskutieren Sie respektvoll, beurteilen Sie Beiträge nach fachlichen Kriterien und nutzen Sie fiktive Beispieldaten.

1. Folgen Sie der [lokalen Einrichtung](installation.md). Erstellen Sie einen Zweig auf Basis des aktuellen Stands von `master`. Beschränken Sie jeden Pull Request auf eine Änderung.
2. Ergänzen Sie einen Regressionstest. Führen Sie die [Entwicklungsprüfungen](development.md) aus. Testen Sie Schemaänderungen mit SQLite und PostgreSQL einschließlich Downgrade und Upgrade. Legen Sie bei Änderungen an der Oberfläche Screenshots der Desktop-, Mobil- und RTL-Ansicht bei.
3. Aktualisieren Sie bei Bedarf [alle Handbuchübersetzungen](localization.md), Migrationen, Beispiele und Drittanbieterhinweise. Geben Sie für wiederverwendeten Code und Ressourcen Originalrepository und Lizenz an. Nehmen Sie keine Websitedaten, Geheimnisse, Sicherungen, generierten Browser-Builds oder rechnerspezifischen Einstellungen in Commits auf.
4. Nutzen Sie Conventional Commits wie `fix(api): preserve draft versions`. Erstellen Sie für veröffentlichungsfähige Pakete mit `pnpm changeset` ein Changeset und beschreiben Sie die Kompatibilität. Dokumentieren Sie inkompatible Änderungen und den Rollback.

## Vor der Prüfung

```sh
git diff --check
pnpm docs:check
pnpm credits:check
pnpm lint
pnpm type-check
pnpm test
```

Listen Sie die tatsächlich durchgeführten Tests, Ergebnisse und verbleibenden Risiken auf. Bestätigen Sie, dass Sie Ihre Arbeit unter [MIT](../../LICENSE) beitragen dürfen. Der [Release-Prozess](releases.md) erfolgt getrennt vom Zusammenführen des Codes.
