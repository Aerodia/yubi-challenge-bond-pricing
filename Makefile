.PHONY: run test demo benchmark docker
YUBI_PYTHON ?= $(if $(wildcard .runtime/bin/python),.runtime/bin/python,.venv/bin/python)

run:
	./scripts/run.sh

test:
	$(YUBI_PYTHON) -m pytest
	node --test tests/web/*.test.mjs

demo:
	$(YUBI_PYTHON) -m bond_engine.cli demo

benchmark:
	$(YUBI_PYTHON) scripts/benchmark.py

docker:
	docker compose up --build
