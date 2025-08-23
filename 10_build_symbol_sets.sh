# /home/gaoda/quant_project/10_build_symbol_sets.sh
#!/usr/bin/env bash
set -euo pipefail
REPO="/home/gaoda/quant_project"
cd "$REPO"

# 仅提示：生成两个清单
echo "Building symbol sets via tools/build_symbol_sets.py ..."
python tools/build_symbol_sets.py
echo "Done. Expect: symbols_spot_500.txt  and  symbols_fut_um.txt"
