#!/usr/bin/env bash
# Builds the DEMPO PWA on Vercel's build machine (Linux). Vercel runs this from the app/ folder.
# Flutter is downloaded on each build (pinned to the version the team uses locally).
# The API address comes from the Vercel environment variable DEMPO_API_BASE_URL.
set -euo pipefail

FLUTTER_VERSION="3.50.3"
FLUTTER_HOME="${HOME}/flutter-${FLUTTER_VERSION}"

# Flutter unpacks its Dart SDK with unzip; install it if the build image lacks it.
if ! command -v unzip >/dev/null 2>&1; then
  (dnf install -y unzip || yum install -y unzip) >/dev/null
fi

if [ ! -x "${FLUTTER_HOME}/bin/flutter" ]; then
  git clone --depth 1 --branch "${FLUTTER_VERSION}" https://github.com/flutter/flutter.git "${FLUTTER_HOME}"
fi
export PATH="${FLUTTER_HOME}/bin:${PATH}"

flutter config --no-analytics >/dev/null
flutter --version
flutter pub get
flutter build web --release --no-wasm-dry-run

# Point the built app at the staging API (no rebuild needed to change it later: edit config.js).
echo "window.DEMPO_API_BASE_URL = \"${DEMPO_API_BASE_URL:-}\";" > build/web/config.js
echo "Built for API: ${DEMPO_API_BASE_URL:-<not set>}"
