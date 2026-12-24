"""Install precheck dependencies in a dedicated ignored tools checkout."""
from pathlib import Path
import subprocess
import sys
from build import IMAGE

tools = Path(sys.argv[1]).resolve()
if tools.exists():
    raise FileExistsError('Supply a new directory for tt-support-tools')
subprocess.run(['git', 'clone', 'https://github.com/TinyTapeout/tt-support-tools.git',
                str(tools)], check=True)
subprocess.run(['git', 'switch', '--detach', 'a329b99ef7e38e8c7953c06e2a02fb94bf67dbdd'],
               check=True, cwd=tools)
bootstrap = """set -eu
mkdir -p /lib64
ln -s $(find /nix/store -name ld-linux-x86-64.so.2 | head -1) /lib64/ld-linux-x86-64.so.2
export LD_LIBRARY_PATH=$(find /nix/store -type d -name lib | paste -sd:)
cd /tools
curl -fsSL https://github.com/astral-sh/uv/releases/download/0.9.18/uv-x86_64-unknown-linux-musl.tar.gz -o uv.tar.gz
echo 'a55ae2d0d53c8f6541bb4d6afc95857ff33a97de8f1d23e9d09acdcb865c4a00  uv.tar.gz' | sha256sum -c -
tar -xzf uv.tar.gz
export UV_PYTHON_INSTALL_DIR=/tools/python UV_CACHE_DIR=/tmp/cache
./uv-x86_64-unknown-linux-musl/uv venv --python 3.11.14 /tools/env
./uv-x86_64-unknown-linux-musl/uv pip install --python /tools/env/bin/python -r precheck/requirements.txt
"""
subprocess.run(['docker', 'run', '--rm', '-v', f'{tools}:/tools:rw', IMAGE,
                'bash', '-lc', bootstrap], check=True)
