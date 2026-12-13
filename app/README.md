# DEMPO app (Flutter web PWA)

Owner: **A – Hamza Rasheed**

## Run

Start the backend first (see the main README), then:

```bash
cd app
flutter pub get
flutter run -d chrome --web-port 5000
```

The app talks to `http://localhost:8000/api/v1` by default. Point it somewhere else with:

```bash
flutter run -d chrome --dart-define=API_BASE_URL=https://staging.example.com/api/v1
```

## Build the PWA

```bash
flutter build web --release --dart-define=API_BASE_URL=https://your-domain/api/v1
```

Serve `build/web` over **HTTPS** (required to install the PWA and use the camera).

Install it:
- **Windows, macOS, Linux:** open the site in Chrome or Edge and click **Install** in the address bar.
- **Android:** Chrome menu → **Install app**.
- **iPhone / iPad:** Safari → Share → **Add to Home Screen**.

## Structure

```
lib/
├── main.dart                 App entry, theme, router
├── core/                     API client, token storage, models, theme, router, permissions
├── shared/widgets.dart       Avatar, status chip, stat card, page header, empty/error views
└── features/
    ├── auth/                 Login, forgot password, auth state
    ├── shell/                Responsive navigation (sidebar / rail / bottom bar), splash
    ├── dashboard/            Dashboard per role
    ├── branches/             Branch list, detail, add/edit
    ├── employees/            Employee list, filters, pagination, detail
    └── profile/              My profile
web/
├── index.html                Splash screen, service worker registration
├── manifest.json             PWA manifest
├── sw.js                     Service worker: cached app shell, offline launch
├── offline.html              Shown when offline and nothing is cached
└── icons/                    App icons (regenerate with tool/make_icons.ps1)
```

## Checks

```bash
flutter analyze
flutter test
```
