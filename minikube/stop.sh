#!/usr/bin/env bash
set -euo pipefail

PROFILE="sibelius-rdd"

minikube stop -p "${PROFILE}"
