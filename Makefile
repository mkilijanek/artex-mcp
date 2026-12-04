# make            build every image locally (tag artex-mcp-<tool>:dev)
# make nmap       build one
# make smoke      smoke-test every built image; make smoke-nmap for one
# make check      offline consistency checks of the lock files
TOOLS := nmap ffuf playwright ghidra
VERSION ?= dev
REVISION ?= $(shell git rev-parse --short HEAD 2>/dev/null)
ARTEX_MIN ?= $(shell python3 -c "import json;print(json.load(open('images.lock'))['artex_min'])")

.PHONY: all check smoke $(TOOLS) $(addprefix smoke-,$(TOOLS))
all: check $(TOOLS)
check:
	python3 -I scripts/check-locks.py
$(TOOLS):
	docker build -f $@/Dockerfile --build-arg VERSION=$(VERSION) --build-arg REVISION=$(REVISION) --build-arg ARTEX_MIN=$(ARTEX_MIN) -t artex-mcp-$@:dev .
smoke: $(addprefix smoke-,$(TOOLS))
$(addprefix smoke-,$(TOOLS)): smoke-%:
	scripts/smoke.sh $*
