# Full pipeline: make all  (about 1 min on a desktop CPU, plus the download)
PY := uv run python -u
export PYTHONUNBUFFERED := 1

.PHONY: all data analyse plots plots-svg export web report test test-py test-ts vendor-check serve clean

all: data analyse plots export web report test

data:          ## download the CMU running trials and check their SHA-256 (data/raw/cmu/, not committed)
	$(PY) -m stride.fetch

analyse:       ## events, spatiotemporal metrics, joint angles, symmetry, sensitivity (results/)
	$(PY) -m stride.analyse

plots:         ## figures (graphs/*.png, graphs/*.pdf)
	$(PY) -m stride.plots

plots-svg:     ## language-neutral SVGs keyed for translation (graphs/svg/; svgo through bunx or npx)
	$(PY) -m stride.plots --svg-neutral

export:        ## the demo run for the browser and its test vectors (export/run.json, export/test_vectors.json)
	$(PY) -m stride.export

web:           ## bundle the demo with Bun (web/dist/)
	cd web && bun run build

report:        ## docs/report.pdf from docs/report.typ (Typst compiler from PyPI, no system install)
	$(PY) -m stride.report

test: test-py test-ts vendor-check

test-py:
	uv run pytest

test-ts:       ## plain TypeScript loader and helpers vs the Python export (Node >= 23.6)
	node --test export/stride-run.test.ts

vendor-check:  ## SHA-256 of the vendored MediaPipe files
	cd web/vendor && sha256sum -c --quiet SHA256SUMS && echo "web/vendor: checksums OK"

serve:         ## the demo on http://127.0.0.1:4340
	cd web && python3 -m http.server 4340 --bind 127.0.0.1

clean:
	rm -rf data
