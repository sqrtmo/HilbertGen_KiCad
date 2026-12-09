#!/bin/sh
# Builds the PCM package zip and prints the values needed for the KiCad addons repository.
set -e
cd "$(dirname "$0")"
VERSION=$(python3 -c "import json;print(json.load(open('metadata.json'))['versions'][0]['version'])")
OUT="dist/HilbertGen-$VERSION.zip"
STAGE=$(mktemp -d)
mkdir -p "$STAGE/plugins/icons" "$STAGE/resources" dist
cp plugin.json requirements.txt hilbert_gen.py gui.py hilbert.py "$STAGE/plugins/"
cp icons/icon-24.png "$STAGE/plugins/icons/"
cp resources/icon.png "$STAGE/resources/"
cp metadata.json "$STAGE/"
rm -f "$OUT"
(cd "$STAGE" && zip -qrX - .) > "$OUT"
INSTALL_SIZE=$(cd "$STAGE" && find . -type f -exec stat -f %z {} + | awk '{s+=$1} END {print s}')
rm -rf "$STAGE"
echo "built:           $OUT"
echo "download_sha256: $(shasum -a 256 "$OUT" | cut -d' ' -f1)"
echo "download_size:   $(stat -f %z "$OUT")"
echo "install_size:    $INSTALL_SIZE"

# metadata.json for the merge request to https://gitlab.com/kicad/addons/metadata
# (goes in packages/<identifier>/metadata.json there); assumes the zip is uploaded to the
# GitHub release tagged v<version>
SHA=$(shasum -a 256 "$OUT" | cut -d' ' -f1)
SIZE=$(stat -f %z "$OUT")
python3 - "$VERSION" "$SHA" "$SIZE" "$INSTALL_SIZE" <<'PY'
import json, sys
version, sha, size, isize = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
m = json.load(open("metadata.json"))
v = m["versions"][0]
v["download_url"] = "https://github.com/sqrtmo/HilbertGen_KiCad/releases/download/v%s/HilbertGen-%s.zip" % (version, version)
v["download_sha256"] = sha
v["download_size"] = size
v["install_size"] = isize
json.dump(m, open("dist/submission-metadata.json", "w"), indent=2)
print("submission:      dist/submission-metadata.json")
PY
