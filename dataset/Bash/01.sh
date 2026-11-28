#!/bin/bash
# backup script
SRC="$HOME/docs"
DEST="/backup"

if [ ! -d "$DEST" ]; then
  mkdir -p "$DEST"
fi

for f in "$SRC"/*.txt; do
  cp "$f" "$DEST"
  echo "Copied $f"
done
