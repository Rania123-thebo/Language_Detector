#!/bin/sh
count=0
while read line; do
  count=$((count + 1))
done < input.txt
echo "Lines: $count"
