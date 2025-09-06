# --------
# Robotic Hand Project — Makefile (Phase 1)
# --------

PY        ?= python
NAME      ?= BBC micro:bit
ADDR      ?=
EOL       ?= \#              # Escape to avoid Make treating '#' as a comment
SCAN      ?= 15
FPS       ?= 24

REQS      := vision_app/requirements.txt

ifneq ($(strip $(ADDR)),)
  ADDR_ARG := --address "$(ADDR)"
else
  ADDR_ARG := --name "$(NAME)"
endif

.PHONY: help install check fmt lint type test scan run-console recv send run-controller
.DEFAULT_GOAL := help

help:
	@echo ""
	@echo "Targets:"
	@echo "  make install         # pip install requirements"
	@echo "  make check           # ruff + black + mypy + pytest"
	@echo "  make scan            # list BLE devices (grab your micro:bit address)"
	@echo "  make run-console     # interactive UART console (type 'open', it sends 'open#')"
	@echo "  make recv            # subscribe to UART notifications"
	@echo "  make send CMD=open   # one-shot send (appends '#')"
	@echo ""
	@echo "Overrides: NAME=\"BBC micro:bit\"  ADDR=<address>  EOL=\"#\"  SCAN=15"
	@echo ""

install:
	@pip install -r $(REQS)

check: lint fmt type test

fmt:
	@black .

lint:
	@ruff check . --fix

type:
	@mypy vision_app

test:
	@pytest

# ---- BLE helpers ----

scan:
	@echo "Scanning for BLE devices (timeout $(SCAN)s)…"
	@$(PY) -m vision_app.ble_scan --scan $(SCAN) || true

run-console:
	@echo "Connecting to $(if $(ADDR),$(ADDR),$(NAME))  (EOL='$(EOL)'; scan=$(SCAN)s)…"
	@$(PY) -m vision_app.ble_uart_console $(ADDR_ARG) --eol "$(EOL)" --scan $(SCAN)

recv:
	@echo "Subscribing to UART notifications from $(if $(ADDR),$(ADDR),$(NAME))…"
	@$(PY) -m vision_app.ble_uart_receive $(ADDR_ARG) --scan $(SCAN)

send:
	@if [ -z "$(CMD)" ]; then echo "Usage: make send CMD=open [NAME='BBC micro:bit']"; exit 2; fi
	@echo "Sending '$(CMD)#' to $(if $(ADDR),$(ADDR),$(NAME))…"
	@$(PY) -m vision_app.ble_uart_send $(ADDR_ARG) --msg "$(CMD)#" --scan $(SCAN)

# Placeholder until Phase 4
run-controller:
	@echo "$(PY) vision_app/ble_controller.py --name \"$(NAME)\" --index 0 --fps $(FPS) --show"
