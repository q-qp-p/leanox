# Lean 4.37 cases from BLean's equality generator (85a8cd9).
# A later failure can hide an incorrectly accepted intermediate lemma.
set -eu
checker=$1
file=$(mktemp)
trap 'rm -f "$file"' EXIT
check() {
  cat data/conversion37/base "data/conversion37/$1" > "$file"
  code=0
  log=$("$checker" check -j "$jobs" "$file" 2>&1) || code=$?
  first=$(printf '%s\n' "$log" | sed -n 's/.*(export line [0-9]*): \([^:]*\):.*/\1/p' | head -1)
  if [ "$code" != "$2" ] || [ "$first" != "$3" ]; then
    printf '%s\n' "$1 at $jobs workers" "$log" >&2
    exit 1
  fi
}
for jobs in 1 8; do
  check acc-chain-prefix 1 first
  check proofType-cold 1 target
  check rebuildDef-chain-prefix 0 ''
  check applyDef-chain-prefix 1 first
  check match-chain-prefix 1 second
done
