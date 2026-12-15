PYTHON := $(shell if [ -x .venv/bin/python ]; then echo .venv/bin/python; else echo python3; fi)
TYPST ?= typst
BUILD_DATE := $(shell date -u +%Y-%m-%d)
PDF_DIR := build/pdfs
WING ?=

STAGES := 00-cad 01-structure 02-analytical 03-aero 04-flutter 05-control 06-actuator
PDFS := $(addprefix $(PDF_DIR)/,$(addsuffix .pdf,$(STAGES)))

.PHONY: all test results pdfs pdf verify-artifacts clean schema-check wing-doc wing-pipeline wing-pdfs-staged

ifneq ($(strip $(WING)),)
ifneq ($(findstring /,$(WING)),)
WING_YAML := $(WING).yaml
WING_SLUG := $(notdir $(basename $(WING)))
else
WING_YAML := wings/$(WING).yaml
WING_SLUG := $(WING)
endif
all: schema-check test wing-pipeline wing-pdfs-staged verify-wing-thesis
else
all: test results pdfs verify-artifacts
endif

pdf: pdfs

schema-check:
	$(PYTHON) scripts/check_wing_schema_staleness.py

wing-doc:
	$(PYTHON) scripts/export_wing_schema.py
	$(PYTHON) scripts/generate_wing_config_doc.py

test:
	$(PYTHON) -m pytest

results:
	$(PYTHON) 02-analytical/run.py
	$(PYTHON) 01-structure/run.py
	$(PYTHON) scripts/generate-spring-sweep-doc.py
	$(PYTHON) 03-aero/targets.py
	$(PYTHON) 04-flutter/targets.py
	$(PYTHON) 05-control/targets.py
	$(PYTHON) 06-actuator/targets.py
	$(PYTHON) scripts/sync-readme-results.py

wing-pipeline:
	@test -f "$(WING_YAML)" || (echo "missing $(WING_YAML)"; exit 1)
	$(PYTHON) -m afs_wing $(WING_YAML)

WING_STAGE_ROOT := build/$(WING_SLUG)/structure_modal

wing-pdfs-staged:
	@test -f $(WING_STAGE_ROOT)/results/summary.json || (echo "run wing-pipeline first"; exit 1)
	mkdir -p build/$(WING_SLUG)/pdfs
	cp -f 02-analytical/report.typ $(WING_STAGE_ROOT)/report.typ
	rm -rf $(WING_STAGE_ROOT)/common
	cp -a common $(WING_STAGE_ROOT)/common
	$(TYPST) compile --root $(WING_STAGE_ROOT) --input build_date=$(BUILD_DATE) \
		$(WING_STAGE_ROOT)/report.typ build/$(WING_SLUG)/pdfs/02-analytical.pdf

$(PDF_DIR):
	mkdir -p $(PDF_DIR)

$(PDF_DIR)/%.pdf: %/report.typ common/report-template.typ results | $(PDF_DIR)
	$(TYPST) compile --root . --input build_date=$(BUILD_DATE) $< $@

pdfs: $(PDFS)

verify-artifacts:
	$(PYTHON) scripts/verify-generated-artifacts.py

verify-wing-thesis:
	@if [ "$(WING)" = "thesis" ]; then $(PYTHON) scripts/verify-wing-thesis-build.py; fi

clean:
	rm -rf build/ 01-structure/out/ 02-analytical/out/