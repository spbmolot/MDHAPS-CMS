# Visueller Editor und wiederverwendbare Abschnitte

## Editor aktivieren

Prüfen Sie im Seitenschema, ob `page.blocks` den Typ `blocks` hat und das aktive Theme die benötigten Blocktypen unterstützt. Siehe `examples/page-builder/content-types.json`. Sichern Sie Ihr aktuelles Schema und prüfen Sie vor dem Import die Vorschau. Der Editor benötigt Schreibzugriff auf den Eintrag oder die Übersetzung.

Öffnen Sie den visuellen Editor neben der Seite oder in ihrem Bearbeitungsformular. Für eine Arbeitsversion können Sie auch `&visual=1` an deren URL anhängen. Prüfsperren gelten weiterhin.

Aktualisieren Sie bei bestehenden Websites zuerst das Theme. Falls `blocks` bereits vorhanden ist, klicken Sie in den Einstellungen des Typs `page` auf **Fehlende Abschnitte hinzufügen**. Vorhandene Felder und Abschnitte bleiben erhalten. Prüfen Sie die Liste und speichern Sie das Schema. Das Beispiel für Studio steht in `examples/studio/site.json`.

## Seite zusammenstellen

1. Wählen Sie in der Bibliothek ein Layout oder einen Abschnitt. Bei vorhandenen Inhalten folgen neue Elemente auf den ausgewählten Block. Default unterstützt Titelbereich, Karten, Text, Galerie und Handlungsaufforderung. Studio bietet Titelbereich und Leistungskatalog. Beide Themes unterstützen außerdem Kennzahlen (`stats`), Arbeitsschritte (`steps`), Zitate (`quote`), Tarife (`pricing`) sowie Fragen und Antworten (`faq`).
2. Bearbeiten Sie Text direkt auf der Seite. Nutzen Sie für Links, Bilder und verschachtelte Listen die Seitenleiste. Ziehen Sie am Griff oder verwenden Sie die Pfeile. Auf langen Seiten finden Sie Abschnitte über Struktur.
3. Legen Sie Innenabstände und Eckenradius fest. Wählen Sie Text- und Hintergrundfarbe, Hintergrundbild, Schriftart, Größe, Stärke und Ausrichtung. Für Raster können Sie 1 bis 4 Spalten und den Abstand zwischen den Elementen einstellen.
4. Kopieren Sie die Gestaltung, wählen Sie einen anderen Abschnitt und fügen Sie dort die Stile ein. Der Inhalt des zweiten Abschnitts bleibt erhalten. Dabei werden die Einstellungen für alle Bildschirmgrößen kopiert.

## Container und Spalten

Fügen Sie einen Container (`container`) hinzu und öffnen Sie ihn in der Gliederung. Ziehen Sie einen Abschnitt hinein oder verwenden Sie die Schaltflächen zum Verschieben. Die Liste `blocks` muss 1 bis 12 Elemente enthalten. Eine weitere Ebene von Containern ist möglich. Der Titelbereich `hero` und der Leistungskatalog `service_grid` bleiben auf der obersten Ebene.

Wählen Sie 1 bis 4 Spalten. Geben Sie in `tracks` jeder Spalte ein Gewicht von 1 bis 12. Bei `[2, 1]` ist die erste Spalte doppelt so breit wie die zweite. Legen Sie den Abstand und die vertikale Ausrichtung (`vertical`) fest. Bestimmen Sie für jeden untergeordneten Abschnitt die Zahl der belegten Spalten (`span`, 1 bis 4). Ändern Sie auf Tablets die Proportionen oder wählen Sie auf Smartphones `[1]`. Ein Abschnitt belegt höchstens die verfügbaren Spalten. Ist das Raster selbst schmaler als 240 Pixel, wechselt es automatisch zu einer Spalte, damit der Inhalt lesbar bleibt.

## Darstellung an die Bildschirmbreite anpassen

Geben Sie in der oberen Werkzeugleiste eine Breite zwischen 320 und 2560 Pixeln ein. Der Editor wechselt automatisch zur passenden Ansicht.

1. Desktop, 1280 Pixel. Legen Sie die Grundwerte für alle Bildschirmgrößen fest. Zeigen Sie beispielsweise die Tarife in drei Spalten an.
2. Tablet, 768 Pixel. Unter 1024 Pixeln ersetzen die Tablet-Einstellungen nur die geänderten Grundwerte. Wählen Sie zwei Spalten.
3. Smartphone, 390 Pixel. Unter 640 Pixeln haben die Smartphone-Einstellungen Vorrang vor denen des Tablets. Wählen Sie eine Spalte. Setzen Sie den Wert auf dem Smartphone zurück, um wieder zwei Spalten zu übernehmen. Setzen Sie ihn auch auf dem Tablet zurück, erscheinen wieder die ursprünglichen drei Spalten.

Für die Sichtbarkeit gelten dieselben Regeln. Um einen auf dem Tablet ausgeblendeten Abschnitt auf dem Smartphone anzuzeigen, wechseln Sie zur Smartphone-Ansicht. Wählen Sie den Abschnitt unter **Struktur** aus und deaktivieren Sie im Bereich **Design** die Option **Abschnitt ausblenden**. Ausgeblendete Blöcke bleiben im Quelltext der Seite. Speichern Sie darin keine vertraulichen Daten.

Blenden Sie den Haupttitelbereich aus und ist keine andere Überschrift erster Ebene sichtbar, erscheint der Seitentitel als `h1`.

Entfernen Sie das Hintergrundbild in der Smartphone-Ansicht, bleibt es auf größeren Bildschirmen erhalten. Setzen Sie die Bildeinstellung zurück, um den geerbten Hintergrund wiederherzustellen. Sie können auch alle Änderungen für eine Bildschirmgröße zurücksetzen oder die Theme-Stile für alle Größen wiederherstellen.

Wechseln Sie die Sprache und prüfen Sie Kontrast und Zeilenumbrüche bei allen drei Breiten. Klicken Sie auf **Übernehmen**, um die Änderungen ins Seitenformular zu übertragen. Speichern Sie den Entwurf und öffnen Sie vor der Veröffentlichung die Website-Vorschau.

## Seitenpakete und globale Stile

Die Bibliothek enthält drei Pakete. Sora eignet sich für eine Töpferei, Loopline für ein digitales Produktstudio und Bruma für Waldhütten. Prüfen Sie die vorgeschlagenen URLs und passen Sie sie an. Nach Prüfung der Rechte und URLs erstellt das System drei Entwürfe in einem Schritt. Bei Konflikten entstehen keine Entwürfe und bestehende Seiten bleiben unverändert. Sie können eine einzelne Seite als Kopie nach dem gewählten Abschnitt einfügen. Prüfen Sie vor der Veröffentlichung Links, Texte und Beispielpreise in Euro.

Wählen Sie im Titelbereich für jede Bildschirmgröße eine Illustration oder stellen Sie das Motiv des Designs wieder her. In Default hat ein hochgeladenes Titelbild Vorrang.

Mit `settings:manage` können Sie die Gestaltung eines Pakets in der Vorschau testen und Farben, Schriften, Seitenbreite, Abstände und Ecken anpassen. Die Vorschau ändert die Website nicht. Globale Stile speichern Sie separat. Sie gelten sofort für alle Seiten des aktiven Themes, auch wenn Sie gerade einen Entwurf bearbeiten. Lokale Einstellungen in `_design` haben Vorrang vor globalen Vorgaben. Die dunkle Farbpalette und die persönliche Akzentfarbe des Besuchers bleiben vorrangig.

## Wiederverwenden und rückgängig machen

Nutzen Sie beim Bearbeiten Rückgängig und Wiederholen. Speichern Sie häufig verwendete Abschnitte in der Bibliothek und fügen Sie eine Kopie auf einer anderen Seite ein. Prüfen Sie darin Links, Übersetzungen und Alternativtexte. Für bereits gespeicherte Änderungen nutzen Sie den [Versionsverlauf](content.md). Prüfen Sie vor dem Vorlagenwechsel die Theme-Kompatibilität.

In Studio laden Editor und Website veröffentlichte Leistungen über `POST /api/public/studio/services` mit bis zu 100 Slugs je Anfrage. Der Katalog liefert die lokalisierte Dauer. Fehlt eine Leistung, prüfen Sie Slug und Veröffentlichungsstatus.

## Abschnitte verknüpft halten

Beim Verschieben bleibt die ID erhalten. Eine Kopie und alle darin kopierten Blöcke erhalten neue IDs. Die Reihenfolge darf in der Übersetzung abweichen. Studio übernimmt die Gestaltung verknüpfter Abschnitte aus dem Original. Default erlaubt eigene Einstellungen. Wählen Sie für unabhängige Abschnitte die Option nur für diese Sprache.

Falls zwei Zitate nicht eindeutig zugeordnet werden können, vergleichen Sie sie im Übersetzungseditor mit dem Original und wählen Sie das jeweilige Gegenstück. Fehlen dem Original IDs, speichern Sie es zuerst mit Bearbeitungsrechten oder bitten Sie die Administration, ältere Seiten vorzubereiten. Prüfen Sie vor der Veröffentlichung die Mobilansicht und die Rückgängig-Funktion.
