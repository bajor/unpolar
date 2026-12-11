#!/bin/zsh
SPIKE=/private/tmp/claude-501/-Users-m-repos-current-unpolar-architecture/847aa92e-ec8e-4876-b34d-2a28dd3a92c4/scratchpad/spike
export PATH=/usr/bin:/bin
UDID=$1
G=group.org.unpolar.HandlerMemoryProbe
/usr/bin/xcrun devicectl device install app --device $UDID $SPIKE/bundle/HandlerMemoryProbe.app 2>&1 | grep -iE "^App installed|error" | head -2
echo "=== model into Library/Caches (576 MB) ==="
time /usr/bin/xcrun devicectl device copy to --device $UDID --domain-type appGroupDataContainer \
  --domain-identifier $G --source $SPIKE/models/pico-t-Q8_0.gguf \
  --destination Library/Caches/pico-t-Q8_0.gguf >/dev/null 2>&1 && echo "  model ok"
for f in $SPIKE/fixtures-pico-t/f*-s*.tsv; do
  /usr/bin/xcrun devicectl device copy to --device $UDID --domain-type appGroupDataContainer \
    --domain-identifier $G --source $f --destination Library/Caches/$(basename $f) >/dev/null 2>&1 \
    || echo "  FAILED $(basename $f)"
done
echo "  fixtures staged"
/usr/bin/xcrun devicectl device info files --device $UDID --domain-type appGroupDataContainer \
  --domain-identifier $G 2>&1 | grep -E "pico-t|f10-s256|probe.jsonl" | head -5
echo "STAGE2-DONE"
