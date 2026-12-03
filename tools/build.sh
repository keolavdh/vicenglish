#!/bin/sh
# Rebuild VicEnglish content.
#   tools/build.sh                 rebuild site/data from content/extracted (no zips needed)
#   tools/build.sh /path/to/zips   unpack and extract department packs first
# Department zips are never put in the repository. Each zip is unpacked into its own
# empty folder outside the repo and read with python3 -I.
set -eu
REPO=$(cd "$(dirname "$0")/.." && pwd)
if [ "$#" -ge 1 ]; then
  ZIPS=$1
  WORK=${WORK:-$REPO/../vicenglish-work}
  mkdir -p "$WORK/raw"
  python3 -I "$REPO/tools/unpack.py" "$WORK/raw" "$ZIPS"/*.zip
  for d in "$WORK"/raw/*/; do
    name=$(basename "$d")
    python3 -I "$REPO/tools/extract.py" "$d" "$name.zip" "$REPO/content/extracted/$name.json"
  done
fi
python3 -I "$REPO/tools/build_content.py" "$REPO/content/extracted" "$REPO/site/data"
python3 -I "$REPO/tools/validate.py" "$REPO/site"
python3 -I "$REPO/tools/review_report.py" "$REPO/site/data" "$REPO/REVIEW.md"
