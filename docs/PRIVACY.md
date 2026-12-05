# Privacy notice — development draft / Datenschutzhinweise – Entwurf

This document describes the intended independent Immich Vega TV client and the current offline prototype. It is not a final store privacy notice. Before submission, the publisher must verify the actual shipped binary, provide legal publisher identity/contact details and finalize applicable legal information.

## English

The offline demo uses synthetic images and does not connect to a real Immich server. The server setup walkthrough uses fixed example addresses for local format checks only. It accepts no real server address or key while the login release gate is closed. The app is designed without project-operated analytics, advertising, tracking or cloud relays.

The application stores language, slideshow duration, shuffle, repeat, fullscreen start, fullscreen hint and image quality preference on the device using local, unencrypted preference storage. These preferences can be reset in Settings. Do not store API credentials in this storage. The current prototype disables real server login; any future enabled connection will send requests directly to the server selected by the user, and the server operator may retain access logs under their own policy. Future credential persistence, image caching and retention must be reviewed separately.

Amazon and the operating system may process data independently according to their own policies. GitHub is used for project development; do not post private media or credentials in public issues.

## Deutsch

Die Offline-Demo nutzt künstliche Bilder und verbindet sich nicht mit einem echten Immich-Server. Der Einrichtungsassistent verwendet feste Beispieladressen ausschließlich zur lokalen Formatprüfung. Solange die Anmeldefreigabe geschlossen ist, nimmt er keine echte Serveradresse und keinen echten Schlüssel an. Die App ist ohne eigene Analyse-, Werbe-, Tracking- oder Cloud-Vermittlungsdienste geplant.

Sprache, Diashow-Dauer, Zufallsreihenfolge, Wiederholung, Vollbildstart, Vollbild-Hinweis und die Bildqualitätseinstellung werden lokal auf dem Gerät unverschlüsselt gespeichert und können in den Einstellungen zurückgesetzt werden. Zugangsdaten gehören nicht in diesen Speicher. Im aktuellen Prototyp ist die echte Serveranmeldung deaktiviert. Bei einer später freigegebenen Verbindung kommuniziert die App direkt mit dem vom Nutzer gewählten Server; dessen Betreiber kann nach eigenen Vorgaben Zugriffsprotokolle speichern. Eine spätere Speicherung von Zugangsdaten, Bilddaten und deren Aufbewahrungsdauer müssen gesondert geprüft werden.

Amazon und das Betriebssystem können unabhängig davon Daten nach eigenen Richtlinien verarbeiten. GitHub dient der Projektentwicklung; private Medien oder Zugangsdaten gehören nicht in öffentliche Issues.

## Before publishing

- Identify the actual publisher and contact point, confirm applicable legal obligations and review the final app's data flows.
- Confirm network and storage behavior on Vega, including dependencies, OS caching, crash reporting and any diagnostics.
- Publish a stable public privacy URL and ensure Amazon submission declarations match the tested release.
- Update this draft whenever behavior changes.

## Native media player review / Prüfung des nativen Medienplayers

The experimental native video player requests documented Vega media services, including the OS media metrics service. Its actual data flows have not yet been verified. No project-operated telemetry is implemented; do not claim that the operating system or native player never transmits diagnostic data. Review this before publication.

Der experimentelle native Videoplayer benötigt dokumentierte Vega-Mediendienste, einschließlich des systemeigenen Media-Metrics-Dienstes. Dessen tatsächliche Datenflüsse sind noch nicht überprüft. Eigene Telemetrie der App ist nicht implementiert; daraus folgt nicht, dass Betriebssystem oder nativer Player niemals Diagnosedaten übertragen. Vor Veröffentlichung prüfen.
