#!/bin/zsh
# One device, the 33.3 shapes: a fresh process per case, evidence pulled per case.
SPIKE=/private/tmp/claude-501/-Users-m-repos-current-unpolar-architecture/847aa92e-ec8e-4876-b34d-2a28dd3a92c4/scratchpad/spike
export PATH=/usr/bin:/bin
UDID=$1
LABEL=$2
OUT=$SPIKE/evidence/$LABEL
mkdir -p $OUT
BID=org.unpolar.HandlerMemoryProbe
launch() {  # name, mode, then probe arguments
  local name=$1; shift
  local mode=$1; shift
  # Overwrite any evidence left on the device by an earlier run. Without this a
  # launch that fails, as every launch on a locked device does, still pulls the
  # previous file and reports it as this run's result.
  : > $OUT/.empty
  /usr/bin/xcrun devicectl device copy to --device $UDID --domain-type appDataContainer \
    --domain-identifier $BID --source $OUT/.empty --destination Documents/$name.jsonl \
    > /dev/null 2>&1
  /usr/bin/xcrun devicectl device process launch --console --terminate-existing \
    --device $UDID $BID --mode $mode --case $LABEL-$name --run $LABEL \
    --out Documents/$name.jsonl "$@" > $OUT/$name.console 2>&1
  local launched=$?
  /usr/bin/xcrun devicectl device copy from --device $UDID --domain-type appDataContainer \
    --domain-identifier $BID --source Documents/$name.jsonl \
    --destination $OUT/$name.jsonl > /dev/null 2>&1
  local pulled=$?
  local events=0
  [ -f $OUT/$name.jsonl ] && events=$(wc -l < $OUT/$name.jsonl | tr -d ' ')
  if [ $launched -ne 0 ]; then
    echo "  $name LAUNCH FAILED (see $name.console)"
  elif [ $pulled -ne 0 ] || [ "$events" -eq 0 ]; then
    echo "  $name NO EVIDENCE"
  else
    echo "  $name ok ($events events)"
  fi
}
engine() {  # name, fixtures, extra
  local name=$1; local fixtures=$2; shift 2
  launch $name engine --model Documents/pico-t-Q8_0.gguf --fixtures Documents/$fixtures \
    --n-ctx 1024 --n-batch 512 --n-seq-max 2 --n-outputs-max 2 --threads 4 \
    --reuse seqcp --checks --repeats 1 "$@"
}
echo "=== $LABEL: tokenizer only ==="
launch vocab-only engine --model Documents/pico-t-Q8_0.gguf --vocab-only
echo "=== $LABEL: filters 1/5/10/15 at s256, n_ubatch 64 ==="
for f in 1 5 10 15; do engine s256-f$f-u64 f$f-s256.tsv --n-ubatch 64; done
echo "=== $LABEL: 10 filters at s64/s128/s512, n_ubatch 64 ==="
for s in 64 128 512; do engine s$s-f10-u64 f10-s$s.tsv --n-ubatch 64; done
echo "=== $LABEL: n_ubatch 128 at s256 ==="
for f in 1 10 15; do engine s256-f$f-u128 f$f-s256.tsv --n-ubatch 128; done
echo "=== $LABEL: three fresh processes, headline shape ==="
for i in 1 2 3; do engine s256-f10-u64-fresh$i f10-s256.tsv --n-ubatch 64; done
echo "=== $LABEL: the same shape inside a window (UI cost) ==="
launch s256-f10-u64-ui engine-ui --model Documents/pico-t-Q8_0.gguf \
  --fixtures Documents/f10-s256.tsv --n-ctx 1024 --n-batch 512 --n-ubatch 64 \
  --n-seq-max 2 --n-outputs-max 2 --threads 4 --reuse seqcp --repeats 1
echo "=== $LABEL: redaction (33.18) ==="
launch redaction redaction --fixtures Documents/priv-fixtures.json --repeats 200
echo "DEVICE-CASES-DONE-$LABEL"
