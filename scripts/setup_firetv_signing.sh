#!/usr/bin/env bash
# Run once on your trusted Mac/PC. Never print or commit the signing key.
set -euo pipefail
umask 077
repo=BenBenPeng/MyTVB
dir="$HOME/.mytvb-signing"
command -v gh >/dev/null || { echo "Install GitHub CLI (on Mac: brew install gh)"; exit 1; }
command -v python3 >/dev/null || { echo "Install Python 3"; exit 1; }
kt="$(command -v keytool || true)"
if command -v brew >/dev/null && brew list --versions openjdk@17 >/dev/null 2>&1; then
  kt="$(brew --prefix openjdk@17)/bin/keytool"
fi
[ -n "$kt" ] || { echo "Install JDK 17 (on Mac: brew install openjdk@17)"; exit 1; }
gh auth status --hostname github.com >/dev/null 2>&1 || gh auth login --hostname github.com --web
[ "$(gh api user --jq .login)" = BenBenPeng ] || { echo "Please sign in to BenBenPeng"; exit 1; }
mkdir -p "$dir"
chmod 700 "$dir"
existing="$(gh secret list --repo "$repo" --json name --jq '.[].name')"
if printf '%s\n' "$existing" | grep -qx MYTVB_SIGNING_BUNDLE; then
  echo "Signing secret already configured; refusing to rotate it."
  exit 0
fi
if [ ! -e "$dir/key.p12" ] && [ ! -e "$dir/password" ]; then
  openssl rand -hex 32 > "$dir/password"
  "$kt" -genkeypair -alias mytvb -keyalg RSA -keysize 3072 -validity 10950 \
    -storetype PKCS12 -keystore "$dir/key.p12" -storepass:file "$dir/password" \
    -dname "CN=MyTVB Fire TV, O=BenBenPeng"
fi
[ -s "$dir/key.p12" ] && [ -s "$dir/password" ] || { echo "Incomplete key backup; stop and restore it."; exit 1; }
python3 - "$dir" <<'PY' | gh secret set MYTVB_SIGNING_BUNDLE --repo "$repo"
import base64, json, pathlib, sys
d=pathlib.Path(sys.argv[1])
print(json.dumps({"keystore":base64.b64encode((d/"key.p12").read_bytes()).decode(), "password":(d/"password").read_text().strip()}))
PY
echo "Signing secret saved. Keep a secure backup of $dir; do not share its files."
gh workflow run firetv160.yml --repo "$repo" --ref main
echo "Build started: https://github.com/$repo/actions/workflows/firetv160.yml"
