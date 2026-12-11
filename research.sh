#!/usr/bin/env bash
set -eu
if [[ "${CORE_RUN:-false}" == true ]]; then exec python -m inv.core_forward; fi
python -m inv.prospective
