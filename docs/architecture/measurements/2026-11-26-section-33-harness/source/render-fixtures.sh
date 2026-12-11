#!/bin/zsh
set -e
SPIKE=/private/tmp/claude-501/-Users-m-repos-current-unpolar-architecture/847aa92e-ec8e-4876-b34d-2a28dd3a92c4/scratchpad/spike
T=/Users/m/repos/current/unpolar-architecture/docs/measurements/2026-11-24-decision-runtime-spike/source
PY=/Users/m/repos/current/basal/.venv/bin/python
export TOKENIZERS_PARALLELISM=false
cd /Users/m/repos/current/basal
echo "=== pico, Polish ==="; $PY $T/make_fixtures.py --model-dir $SPIKE/models/pico --out-dir $SPIKE/fixtures
echo "=== pico, English ==="; $PY $T/make_fixtures.py --model-dir $SPIKE/models/pico --english --out-dir $SPIKE/fixtures-en
echo "=== pico-t, Polish, same states ==="; $PY $T/make_fixtures.py --model-dir $SPIKE/models/pico-t --out-dir $SPIKE/fixtures-pico-t --states-from $SPIKE/fixtures/fixtures.json
echo "=== pico-t, English, same states ==="; $PY $T/make_fixtures.py --model-dir $SPIKE/models/pico-t --english --out-dir $SPIKE/fixtures-pico-t-en --states-from $SPIKE/fixtures-en/fixtures.json
echo "=== files ==="; ls -l $SPIKE/fixtures $SPIKE/fixtures-pico-t | head -20
echo "FIXTURES-DONE"
