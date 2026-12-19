.PHONY: up health telemetry doctor prepare-videos test lint eval eval-quick download-assets report clean

PYTHON ?= python3
EVAL_PYTHON ?= ../crowd-risk-guard/.venv/bin/python

up:
	bash start.sh

health:
	curl -s http://127.0.0.1:8000/health | $(PYTHON) -m json.tool

telemetry:
	curl -s http://127.0.0.1:8000/api/telemetry | $(PYTHON) -m json.tool

doctor:
	$(PYTHON) scripts/preflight.py

prepare-videos:
	$(PYTHON) eval/prepare_camera_videos.py

test:
	$(PYTHON) tests/test_review.py
	$(PYTHON) -m py_compile app/server.py app/excel.py eval/datasets.py eval/run_benchmarks.py eval/generate_report.py
	@if [ -d ../street-suite ]; then (cd ../street-suite && node tests/test_conditions.js); fi
	@if [ -x ../crowd-risk-guard/.venv/bin/pytest ]; then (cd ../traffic-intrusion-guard && ../crowd-risk-guard/.venv/bin/pytest -q tests/test_speed.py); fi

lint:
	$(PYTHON) -m py_compile app/server.py app/excel.py eval/*.py scripts/preflight.py
	node --check ui/desk.js

download-assets:
	$(PYTHON) eval/download_assets.py

eval:
	$(EVAL_PYTHON) eval/run_benchmarks.py

eval-quick:
	$(EVAL_PYTHON) eval/run_benchmarks.py --quick

report:
	$(PYTHON) eval/generate_report.py

clean:
	rm -rf __pycache__ app/__pycache__ eval/__pycache__ .pytest_cache
