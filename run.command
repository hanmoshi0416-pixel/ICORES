#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONPATH="$PWD/src"
export MPLCONFIGDIR="$PWD/.mplconfig"
.venv/bin/python scripts/guard.py
.venv/bin/python scripts/check_environment.py
.venv/bin/python -m pytest tests/test_research_protocol.py tests/test_core_pipeline.py tests/test_allocation_polisher.py tests/test_fixed_external_ports.py tests/test_simulation_timing.py tests/test_manual_neighbors.py tests/test_e2_analysis.py tests/test_e3_analysis.py tests/test_e4_analysis.py tests/test_e4b_refinement.py tests/test_e8_analysis.py -q
.venv/bin/python scripts/research.py prepare
.venv/bin/python scripts/research.py small
.venv/bin/python scripts/research.py full --budget 120
.venv/bin/python scripts/local_search.py
.venv/bin/python scripts/area_sensitivity.py
.venv/bin/python scripts/research.py polish
.venv/bin/python scripts/research.py simulate
.venv/bin/python scripts/efficiency.py
.venv/bin/python scripts/analyze.py
.venv/bin/python scripts/report.py
.venv/bin/python scripts/verify.py
