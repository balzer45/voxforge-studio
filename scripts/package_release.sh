#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DIST_DIR="$ROOT_DIR/dist"
PYTHON="$ROOT_DIR/.venv/bin/python"

mkdir -p "$DIST_DIR"
rm -f "$DIST_DIR"/voxforge_studio-* "$DIST_DIR"/voxforge-studio-*

echo "==> Building VoxForge Studio source tarball & wheel..."
"$PYTHON" -c "
import pathlib, tarfile, zipfile, tomllib

root = pathlib.Path(r'$ROOT_DIR')
dist = root / 'dist'
meta = tomllib.loads((root / 'pyproject.toml').read_text())['project']
ver = meta['version']
pkg_name = 'voxforge_studio'

# 1. Build clean pure-Python wheel (.whl) offline including static UI assets
whl_path = dist / f'{pkg_name}-{ver}-py3-none-any.whl'
dist_info = f'{pkg_name}-{ver}.dist-info'

def include_file(p: pathlib.Path) -> bool:
    parts = set(p.parts)
    if '__pycache__' in parts or '.pytest_cache' in parts:
        return False
    return p.is_file() and p.suffix not in ('.pyc', '.pyo')

with zipfile.ZipFile(whl_path, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
    for p in sorted((root / 'voxforge').rglob('*')):
        if include_file(p):
            zf.write(p, p.relative_to(root).as_posix())
    metadata_txt = (
        f'Metadata-Version: 2.1\n'
        f'Name: voxforge-studio\n'
        f'Version: {ver}\n'
        f'Summary: {meta[\"description\"]}\n'
        f'Requires-Python: {meta[\"requires-python\"]}\n'
        f'License: Apache-2.0\n'
    )
    zf.writestr(f'{dist_info}/METADATA', metadata_txt)
    zf.writestr(f'{dist_info}/WHEEL', 'Wheel-Version: 1.0\nGenerator: voxforge-packager\nRoot-Is-Purelib: true\nTag: py3-none-any\n')
    zf.writestr(f'{dist_info}/entry_points.txt', '[console_scripts]\nvoxforge = voxforge.cli:main\n')
    zf.writestr(f'{dist_info}/RECORD', '')

# 2. Build clean redistributable source bundle (.tar.gz) excluding venv/models/takes/dist
tgz_path = dist / f'voxforge-studio-{ver}.tar.gz'
skip_top = {'.venv', 'models', 'dist', 'build', '.pytest_cache', '.git'}
with tarfile.open(tgz_path, 'w:gz') as tf:
    for p in sorted(root.rglob('*')):
        rel = p.relative_to(root)
        if not p.is_file():
            continue
        if rel.parts[0] in skip_top:
            continue
        if len(rel.parts) >= 2 and rel.parts[0] == 'outputs' and rel.parts[1] == 'takes':
            continue
        if '__pycache__' in rel.parts or p.suffix in ('.pyc', '.pyo'):
            continue
        if rel.parts[0].endswith('.egg-info'):
            continue
        tf.add(p, arcname=f'voxforge-studio-{ver}/{rel.as_posix()}')

print('Built:', whl_path.name, f'({whl_path.stat().st_size/1024:.1f} KB)')
print('Built:', tgz_path.name, f'({tgz_path.stat().st_size/1024:.1f} KB)')
"
ls -lh "$DIST_DIR"
