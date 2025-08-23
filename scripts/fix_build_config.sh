#!/usr/bin/env bash
set -euo pipefail
REPO="/home/gaoda/quant_project"
cd "$REPO"

echo "==> Backing up legacy build files (if any)"
mkdir -p legacy_build_backup
for f in setup.py setup.cfg MANIFEST.in; do
  if [[ -f "$f" ]]; then
    git rm -f "$f" 2>/dev/null || mv "$f" legacy_build_backup/ || true
  fi
done

echo "==> Rewriting pyproject.toml (pure PEP 621, src-layout)"
cat > pyproject.toml <<'EOF'
[build-system]
requires = ["setuptools>=70", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "quant_project"
version = "0.1.0"
description = "Quant research scaffold: ClickHouse+MinIO data lake, Binance backfill with resume, ETL + CLI"
readme = { file = "README.md", content-type = "text/markdown" }
requires-python = ">=3.11"
authors = [{ name = "you" }]
dependencies = [
  "clickhouse-connect>=0.7.10",
  "httpx>=0.27.0",
  "typer[all]>=0.12.3",
  "pydantic>=2.7",
  "pydantic-settings>=2.3",
  "tenacity>=8.3",
  "tqdm>=4.66",
  "python-dateutil>=2.9",
  "rich>=13.7",
]
classifiers = [
  "Development Status :: 3 - Alpha",
  "Intended Audience :: Financial and Insurance Industry",
  "License :: OSI Approved :: MIT License",
  "Operating System :: OS Independent",
  "Programming Language :: Python :: 3",
  "Programming Language :: Python :: 3.11",
  "Programming Language :: Python :: 3.12",
  "Topic :: Office/Business :: Financial :: Investment",
]

# 安装后提供命令行 `quant`
[project.scripts]
quant = "quant_project.cli:app"

# src 布局
[tool.setuptools]
package-dir = {"" = "src"}

[tool.setuptools.packages.find]
where = ["src"]

# 代码风格
[tool.ruff]
line-length = 100
EOF

echo "==> Done. Now reinstall in your venv:"
echo "source .venv/bin/activate && pip install -U pip && pip install -e ."
