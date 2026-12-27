#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
upstream=https://github.com/xiaoyang111222/cn-math-taxonomy.git
revision=$(git ls-remote "$upstream" refs/heads/main | awk '{print $1}')
[[ "$revision" =~ ^[0-9a-f]{40}$ ]] || { echo "Unable to resolve upstream main" >&2; exit 1; }
base="https://raw.githubusercontent.com/xiaoyang111222/cn-math-taxonomy/$revision"
# A fresh checkout is required. Never overwrite a user's existing local snapshot.
[[ ! -e source-data ]] || { echo "source-data already exists; use a fresh checkout" >&2; exit 1; }
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
for name in topics questions; do
  curl --fail --silent --show-error --location --retry 3 --connect-timeout 15 --max-time 120 "$base/data/$name.json" -o "$tmp/$name.json"
done
curl --fail --silent --show-error --location --retry 3 --connect-timeout 15 --max-time 120 "$base/LICENSE" -o "$tmp/LICENSE"
# Stop and review if upstream changes its license; no automatic re-licensing.
cmp -s "$tmp/LICENSE" SOURCE-LICENSE.txt || { echo 'Upstream license changed; manual review required.' >&2; exit 1; }
python3 - "$tmp" <<'PY'
import json, pathlib, sys
p=pathlib.Path(sys.argv[1]); topics=json.loads((p/'topics.json').read_text()); questions=json.loads((p/'questions.json').read_text())
assert isinstance(topics,list) and isinstance(questions,list) and len(topics)>=1000 and len(questions)>=10000
ids={t['id'] for t in topics}; assert len(ids)==len(topics)
assert len({q['id'] for q in questions})==len(questions)
assert all(q['topicId'] in ids for q in questions)
PY
printf '%s\n' "$revision" > "$tmp/revision.txt"
mkdir source-data
cp "$tmp/topics.json" "$tmp/questions.json" "$tmp/revision.txt" source-data/
printf 'Upstream commit: %s\n' "$revision"
