# Amazon Appstore listing — conditional photo-first draft

Status: internal preparation only, 2026-12-08. Not submission-ready.
The present candidate is offline-gated and cannot be advertised as a working
self-hosted client. Copy below is conditional on the actual live-photo release
passing its gates. No console changes, publication or final naming decision.

## Working product identity

Working title: Immich Vega TV (pending name/mark rights review).
Alternative descriptive working title if permission is not available:
Self-hosted Photo Viewer. Do not select or register this name without checking
rights, availability and whether it accurately identifies the product.
Use original artwork, no Immich/FUTO/Amazon logos or endorsement claims.
Independent client; not the official Immich app.

Suggested category: Photos & Video or closest available photo category, verify
in actual Fire TV console. Proposal: free, no app-operated ads, no IAP.
DE/EN localization. Regions and supported device list remain undecided.
Do not place price, ASIN or ratings in storefront copy.

## German (conditional copy)

Short description:
Eigene Immich-Fotos auf dem Fernseher ansehen – mit Galerie und Diashow.

Long description:
Betrachte deine selbst gehostete Immich-Fotomediathek auf dem Fernseher.
Diese unabhängige App ist auf die Bedienung mit der Fernbedienung ausgelegt.

Durchstöbere Alben und Zeitleiste, öffne Fotos in der Bildvorschau und
starte eine Diashow. Wähle die Anzeigedauer sowie Wiederholung und
Zufallsreihenfolge in den Einstellungen.

Voraussetzung ist ein eigener, kompatibler Immich-Server mit erreichbarer
HTTPS-Adresse, öffentlich vertrauenswürdigem Zertifikat und einem
API-Schlüssel mit den erforderlichen Leserechten. Der Schlüssel wird
nicht dauerhaft in den App-Einstellungen gespeichert. Bei Verlassen
des Vordergrunds endet die Live-Sitzung.

Die App ist ein unabhängiger Client, kein Hosting-Dienst und keine
offizielle App des Immich-Projekts. Private Videowiedergabe, Uploads,
Bearbeitung und Serververwaltung sind in dieser Foto-Version nicht enthalten.

Proposed feature bullets (validate each against shipped build):
- Alben und Foto-Zeitleiste auf dem Fernseher
- Bildvorschau und konfigurierbare Diashow
- Bedienung mit der Fernbedienung
- Direkte HTTPS-Verbindung zum eigenen kompatiblen Immich-Server
- Deutsch und Englisch

Keywords: Fotogalerie, Diashow, Fotos, selbst gehostet, Mediathek.
Use Immich compatibility wording only after rights review.

## English (conditional copy)

Short description:
Browse photos from your self-hosted Immich library on TV, with slideshows.

Long description:
View your self-hosted Immich photo library on your television. This
independent client is designed for navigation with a remote control.

Browse albums and the photo timeline, open photo previews, and start
a slideshow. Choose the display interval, repeat and shuffle options.

Requires a compatible Immich server with a reachable HTTPS address,
a publicly trusted certificate and an API key with the required read
permissions. The key is not permanently saved in app preferences.
Live sessions end when the app leaves the foreground.

This is an independent client, not a hosting service or an official
Immich app. Private video playback, uploads, editing and server
administration are not included in this photo version.

Proposed feature bullets (validate each against shipped build):
- TV photo gallery and albums
- Photo previews and configurable slideshows
- Remote-control navigation
- Direct HTTPS connection to your compatible Immich server
- German and English

Keywords: photo gallery, slideshow, self-hosted, photos, photo library.

## Asset capture plan (not created)

Amazon official indexed guidance checked on 2026-12-08:
https://developer.amazon.com/docs/app-submission/add-store-listing-information
https://developer.amazon.com/docs/app-testing/live-app-testing-getting-started
https://developer.amazon.com/docs/policy-center/listing-promo

| Asset | Planned requirement | Status |
| --- | --- | --- |
| Square icon | 512 x 512 PNG | Original artwork and rights pending |
| Fire TV icon | 1280 x 720 PNG | Pending |
| Fire TV background | 1920 x 1080 JPG or 24-bit PNG, no alpha | Pending |
| Fire TV screenshots | 3–10, 1920 x 1080 landscape JPG or 24-bit PNG, no alpha | Capture from actual release |
| Optional promotional art/video | Defer | Not needed for initial preparation |

Full listing page fetch unavailable; current indexed official excerpts and
LAT guidance used. Recheck exact asset fields and file restrictions in
the actual console. Do not use scaled Mac window screenshots, invented
mockups or a gated setup screenshot to claim a functioning live client.
Use device-native captures after release approval with synthetic library
only. Suggested sequence: album overview, timeline/gallery, large image
viewer, slideshow controls, display/language settings. Use actual shipped
locale where relevant; no account names, keys, private server URLs or
personal photos. Do not claim features not available on both tracks
if a shared listing is selected.

## Submission data still required

Publisher legal name and approved public support contact, website,
stable HTTPS privacy URL, corresponding-source delivery and rights records.
Actual tested version/OS/device matrix, final regions and language selection,
content/age questionnaire and policy declarations. Separate approved
review environment with restricted synthetic account and private instructions.
No invented email address, public test credentials or legal declarations.
Final exact VPKG, metadata, graphics and account submission require
operator approval. No upload or publication in this work.
