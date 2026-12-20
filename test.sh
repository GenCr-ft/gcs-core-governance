#!/usr/bin/env bash
set -euo pipefail
python3 scripts/verify_agent_context_parity.py
python3 scripts/verify_lifecycle_gate_parity.py
python3 scripts/verify_taxonomy_parity.py
python3 scripts/verify_node_pin.py
python3 scripts/verify_node_pin.py --self-test
python3 scripts/verify_tool_pins.py
python3 scripts/verify_tool_pins.py --self-test
python3 scripts/verify_agents_md_parity.py
