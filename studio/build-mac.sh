#!/bin/bash
set -eu
cd "$(dirname "$0")"
target="${1:-$PWD/拾页.app}"
skills="${SHIYE_SKILLS:-$PWD/../skills}"
[ ! -e "$target" ] || { echo '请指定未占用的 .app 路径'; exit 1; }
test -e "$skills/novel-workbench-ultra/scripts/memory_engine.py"
res="$target/Contents/Resources"
mkdir -p "$res/skills" "$target/Contents/MacOS"
cp *.py "$res/"
cp -R web "$res/"
for skill in webnovel-craft-master webnovel-anti-ai-craft webnovel-horror-serial-craft novel-workbench-ultra; do
    mkdir -p "$res/skills/$skill"
    cp "$skills/$skill/SKILL.md" "$res/skills/$skill/"
done
for rel in webnovel-craft-master/references/chapter-craft.md webnovel-horror-serial-craft/references/horror-and-serial-techniques.md novel-workbench-ultra/references/03-model-optimization-profiles.md novel-workbench-ultra/references/04-anti-ai-and-living-human.md novel-workbench-ultra/scripts/memory_engine.py novel-workbench-ultra/scripts/novel_radar.py novel-workbench-ultra/memory/anti_patterns_dynamic.json novel-workbench-ultra/memory/evolution_ledger.jsonl; do
    mkdir -p "$res/skills/$(dirname "$rel")"
    cp "$skills/$rel" "$res/skills/$rel"
done
cat > "$target/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<plist version="1.0"><dict>
<key>CFBundleExecutable</key><string>Shiye</string>
<key>CFBundleIdentifier</key><string>local.myx832.shiye</string>
<key>CFBundleDisplayName</key><string>拾页</string>
<key>CFBundleName</key><string>拾页</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleVersion</key><string>4</string>
<key>CFBundleShortVersionString</key><string>1.2.0</string>
<key>NSAppTransportSecurity</key><dict><key>NSAllowsLocalNetworking</key><true/></dict>
</dict></plist>
PLIST
iconset=$(mktemp -d)/Shiye.iconset
mkdir -p "$iconset"
swift Icon.swift "$iconset"
iconutil -c icns "$iconset" -o "$res/Shiye.icns"
/usr/libexec/PlistBuddy -c "Add :CFBundleIconFile string Shiye" "$target/Contents/Info.plist"
swiftc App.swift -o "$target/Contents/MacOS/Shiye"
codesign -fs - "$target"
