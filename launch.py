#!/usr/bin/env python3
"""Portable first-run bootstrap; no admin privileges and no global installation."""
import argparse
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import venv

ROOT = Path(__file__).resolve().parent

def main():
    parser = argparse.ArgumentParser(description='Set up and launch BrandLens locally.')
    parser.add_argument('--render', action='store_true', help='Install optional Playwright and Chromium')
    parser.add_argument('--no-open', action='store_true', help='Do not open a browser window')
    parser.add_argument('--setup-only', action='store_true')
    parser.add_argument('--port', type=int, default=8765)
    args = parser.parse_args()
    if sys.version_info < (3, 10):
        parser.exit(1, 'BrandLens needs Python 3.10 or newer. Install Python, then run again.\n')
    envdir = ROOT / '.venv'
    python = envdir / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    if not python.exists():
        print('Creating the local Python environment...', flush=True)
        venv.EnvBuilder(with_pip=True).create(envdir)
    check = subprocess.run([str(python), '-c', 'import requests, bs4, lxml, jsonschema'], capture_output=True)
    if check.returncode:
        print('Installing core dependencies. Internet is needed for first-time setup.', flush=True)
        subprocess.run([str(python), '-m', 'pip', 'install', '-r', str(ROOT/'requirements.txt')], check=True)
    if args.render:
        subprocess.run([str(python), '-m', 'pip', 'install', '-r', str(ROOT/'requirements-render.txt')], check=True)
        subprocess.run([str(python), '-m', 'playwright', 'install', 'chromium'], check=True)
    if args.setup_only:
        print('Setup complete. Run Start website.cmd, or python launch.py.')
        return
    command = [str(python), str(ROOT/'website/server.py'), '--port', str(args.port)]
    if not args.no_open:
        command.append('--open')
    print('Starting BrandLens. Keep this window open; Ctrl+C stops it.', flush=True)
    subprocess.run(command, cwd=ROOT, check=True)

if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f'Setup/start failed: {exc}\nCheck Python and your internet connection. See START_HERE.md.', file=sys.stderr)
        sys.exit(1)
