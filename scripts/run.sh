#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")/.."

# Bootstrap only the pinned package manager; uv resolves the hashed frozen lockfile.
if [ -x .venv/bin/uv ]; then
  yubi_uv=.venv/bin/uv
elif [ -x .tools/bootstrap/bin/uv ]; then
  yubi_uv=.tools/bootstrap/bin/uv
else
  python3 -m venv .tools/bootstrap
  .tools/bootstrap/bin/python -m pip install --disable-pip-version-check 'uv==0.8.15'
  yubi_uv=.tools/bootstrap/bin/uv
fi

# Keep managed Python downloads within the project, and isolate from a developer's venv.
export UV_PYTHON_INSTALL_DIR="$PWD/.tools/python"
export UV_PROJECT_ENVIRONMENT="$PWD/.runtime"
export UV_NATIVE_TLS=true
"$yubi_uv" sync --frozen --extra dev --python 3.13.7
exec .runtime/bin/bond-engine serve --host 127.0.0.1 --port "${PORT:-8000}"
