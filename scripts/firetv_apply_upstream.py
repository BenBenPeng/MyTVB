#!/usr/bin/env python3
"""Apply the Fire TV changes to a clean upstream release, or fail closed."""
import argparse
import json
from pathlib import Path
import re

p = argparse.ArgumentParser()
p.add_argument("source", type=Path)
p.add_argument("tag")
p.add_argument("--out", type=Path, required=True)
a = p.parse_args()
root = a.source
version = a.tag.removeprefix("v")
if not re.fullmatch(r"\d+\.\d+\.\d+", version):
    raise SystemExit("Unexpected upstream tag: " + a.tag)

def replace(path, old, new, count=1):
    f = root / path
    text = f.read_text(encoding="utf-8")
    if text.count(old) != count:
        raise SystemExit(f"Patch conflict: {path}; refusing automatic release")
    f.write_text(text.replace(old, new), encoding="utf-8")

base = "app/src/main/java/com/mytvb/feature/player/view/"
replace(base+"MyPlayerView.kt",
    "    override fun dispatchKeyEvent(event: KeyEvent): Boolean {\n        logDpadCenterDiagnostics(event)",
    """    override fun dispatchKeyEvent(event: KeyEvent): Boolean {
        // Fire TV NUMPAD_ENTER (160) is equivalent to OK.
        if (event.keyCode == KeyEvent.KEYCODE_NUMPAD_ENTER) {
            return dispatchKeyEvent(KeyEvent(
                event.downTime, event.eventTime, event.action,
                KeyEvent.KEYCODE_DPAD_CENTER, event.repeatCount, event.metaState,
                event.deviceId, event.scanCode, event.flags, event.source
            ))
        }
        logDpadCenterDiagnostics(event)""")
replace(base+"PlayerControlButton.kt",
    "if (keyCode == KeyEvent.KEYCODE_DPAD_CENTER || keyCode == KeyEvent.KEYCODE_ENTER) {",
    """if (keyCode == KeyEvent.KEYCODE_DPAD_CENTER ||
            keyCode == KeyEvent.KEYCODE_ENTER ||
            keyCode == KeyEvent.KEYCODE_NUMPAD_ENTER
        ) {""", 2)
replace("app/src/main/java/com/mytvb/core/common/update/ApkUpdater.kt",
        'private const val GITHUB_OWNER = "qianxuntudou-ops"',
        'private const val GITHUB_OWNER = "BenBenPeng"')
replace("app/src/main/java/com/mytvb/ui/activity/MainActivity.kt",
        'getCachedString("startup_update_check", "关")', 'getCachedString("startup_update_check", "开")')
replace("app/src/main/java/com/mytvb/feature/settings/SettingsFragment.kt",
        'stored(KEY_STARTUP_UPDATE_CHECK, R.string.startup_update_check, "关")',
        'stored(KEY_STARTUP_UPDATE_CHECK, R.string.startup_update_check, "开")')
replace("scripts/verify_release_assets.sh",
        'REPO="qianxuntudou-ops/MyTVB"', 'REPO="BenBenPeng/MyTVB"')

gradle = (root/"app/build.gradle.kts").read_text(encoding="utf-8")
name = re.search(r'versionName\s*=\s*"([^"]+)"', gradle)
code = re.search(r'versionCode\s*=\s*(\d+)', gradle)
if not name or name.group(1) != version or not code:
    raise SystemExit("Gradle version does not match upstream release tag")
meta_path = root/"version.json"
meta = json.loads(meta_path.read_text(encoding="utf-8"))
if meta.get("version") != version:
    raise SystemExit("Upstream version.json does not match tag")
meta["apk"] = f"MyTVB-v{version}-release.apk"
meta["versionCode"] = int(code.group(1))
meta["notes"] = str(meta.get("notes", "")) + "\nFire TV 专属修复：播放控制支持键码 160，保留 23/66。"
meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
a.out.mkdir(parents=True, exist_ok=True)
(a.out/"version.json").write_text(meta_path.read_text(encoding="utf-8"), encoding="utf-8")
(a.out/"notes.txt").write_text(meta["notes"]+"\n\n独立包名 com.mytvb.firetv，ARM64 / ARMv7，固定签名。\n", encoding="utf-8")
print(f"Validated version {version}, code {code.group(1)}")
