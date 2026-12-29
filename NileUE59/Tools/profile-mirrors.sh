#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
name="${1:?fresh id}"; [[ "$name" =~ ^[a-zA-Z0-9_-]+$ ]] || exit 64
for kind in no_trace no_coat full; do
    case $kind in
        no_trace)export NILE_BENCH_NO_TRACE=1;unset NILE_BENCH_NO_COAT ;;
        no_coat)export NILE_BENCH_NO_COAT=1;unset NILE_BENCH_NO_TRACE ;;
        full)unset NILE_BENCH_NO_TRACE NILE_BENCH_NO_COAT ;;
    esac
    echo "$kind"
    bash Tools/bench.sh after "$name-$kind" 1920 120 motion 1 | tail -6
done
