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

## Scoped photo candidate: data-flow review / Datenflussprüfung (2026-12-08)

Development evidence, not final privacy notice. The login gate is still
closed and the installed gated candidate predates the latest form hardening.

| Data | Intended live-photo processing and retention |
| --- | --- |
| Server address and API key | User input for a session, in React/native memory; direct HTTPS to selected server. No preference write. UI draft cleared on connection attempt, disconnect, non-active lifecycle, leaving setup for settings, and relevant back actions. Old draft callbacks invalidated; secret input requests masking and no autocomplete. No guarantee that keyboard, JS, native or OS copies are physically erased. |
| Server/version, albums, visible people, asset metadata | Authenticated bounded requests; metadata held in client/UI memory. Some filenames, dates, people names and album relationships are personal data. Not sent to project-operated relay or analytics by this code. UI metadata discarded on disconnect, without a secure-memory-erasure claim. |
| Thumbnail and preview files | Native app-private candidate root /tmp/immich-image-store-v1; bounded per-region leases, path removal on release/scope/close and recovery on next admission. Host tests and limited direct Vega policy tests support parts of this design; actual successful transfer and cleanup on retail Vega are not established. Decoded renderer/GPU retention remains unresolved. |
| Preferences | Seven allowlisted display/language/slideshow fields in unencrypted local storage; reset removes the preference record, not an external Immich account or server data. |
| Video | Private video listing/playback unavailable in future live UI until separately admitted; local synthetic video still uses native media services and diagnostic lifecycle logging. |
| Network/OS | The selected server, its reverse proxy and network/DNS infrastructure can observe appropriate connection information. Server operator may log requests. Amazon OS, media metrics, keyboard/input and crash-report behavior require target-device review. |

**Deutsch:** Die geplante Foto-Anwendung soll ausschließlich während
einer Sitzung direkt per HTTPS mit dem ausgewählten Immich-Server
kommunizieren. Der Schlüssel und die Serveradresse werden nicht in den
App-Einstellungen gespeichert. Bildvorschauen werden zur Darstellung
vorübergehend im privaten App-Dateibereich abgelegt. Die App soll diese
Dateien beim Bereichswechsel und Sitzungsende kontrolliert freigeben.
Das ist keine Zusicherung einer physischen Löschung aus Arbeitsspeicher,
GPU, Betriebssystemcaches oder Datenträgern. Metadaten wie Dateinamen,
Zeitangaben und Personennamen können personenbezogene Daten sein.
Die App erstellt oder löscht keine Immich-Benutzerkonten auf dem Server.
Die lokale Einstellungsrücksetzung betrifft nur die gespeicherten
Anzeige- und Wiedergabepräferenzen. Systemdienste und der Betreiber
des ausgewählten Servers können Daten eigenständig verarbeiten.

Before publication: inspect actual release build and manifest, verify
real device input behavior, network and retention, private file recovery,
OS services, crash/reporting behavior and local reset. Confirm final
publisher/contact and applicable legal disclosures. Do not treat the
draft table as a completed legal assessment, verified data-safety
declaration or promise of no system telemetry.
