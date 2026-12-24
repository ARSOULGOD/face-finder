#!/usr/bin/env bash
# Downloads the FaceNet-512 face model (deepface "Facenet512" converted to TFLite)
# from the shubham0204/OnDevice-Face-Recognition-Android project history.
# The model is not in git because of its size (~45 MB).
set -euo pipefail
cd "$(dirname "$0")/.."

URL="https://raw.githubusercontent.com/shubham0204/OnDevice-Face-Recognition-Android/e8d51c97aff6edd2c3d10acc6850617b3385d499/app/src/main/assets/facenet_512.tflite"
OUT="app/src/main/assets/facenet_512.tflite"
SIZE=47058600

mkdir -p "$(dirname "$OUT")"
curl -fsSL --retry 3 -o "$OUT" "$URL"

ACTUAL=$(wc -c < "$OUT" | tr -d ' ')
if [ "$ACTUAL" != "$SIZE" ]; then
  rm -f "$OUT"
  echo "Downloaded file is $ACTUAL bytes, expected $SIZE. Deleted it; try again." >&2
  exit 1
fi
echo "Saved $OUT"
