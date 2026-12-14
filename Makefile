PYTHON := $(shell if [ -x .venv/bin/python ]; then echo .venv/bin/python; else echo python3; fi)
TYPST ?= typst
BUILD_DATE := $(shell date -u +%Y-%m-%d)
PDF_DIR := build/pdfs

STAGES := 00-cad 01-structure 02-analytical 03-aero 04-flutter 05-control 06-actuator
PDFS := $(addprefix $(PDF_DIR)/,$(addsuffix .pdf,$(STAGES)))

.PHONY: all test results pdfs pdf verify-artifacts clean

all: test results pdfs verify-artifacts

pdf: pdfs

test:
	$(PYTHON) -m pytest

results:
	$(PYTHON) 02-analytical/run.py
	$(PYTHON) 01-structure/run.py
	$(PYTHON) 03-aero/targets.py
	$(PYTHON) 04-flutter/targets.py
	$(PYTHON) 05-control/targets.py
	$(PYTHON) 06-actuator/targets.py
	$(PYTHON) scripts/sync-readme-results.py

$(PDF_DIR):
	mkdir -p $(PDF_DIR)

$(PDF_DIR)/%.pdf: %/report.typ common/report-template.typ results | $(PDF_DIR)
	$(TYPST) compile --root . --input build_date=$(BUILD_DATE) $< $@

pdfs: $(PDFS)

verify-artifacts:
	$(PYTHON) scripts/verify-generated-artifacts.py

clean:
	rm -rf build/ 01-structure/out/ 02-analytical/out/