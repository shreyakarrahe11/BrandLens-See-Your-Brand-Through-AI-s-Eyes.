#!/usr/bin/env python3
"""Validate and package the marketplace; omit disposable caches and private run data."""
import argparse
import json
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from shared.reporting import validate_report

EXCLUDED = {'.git','.venv','venv','node_modules','__pycache__','.pytest_cache','.preview-tools','var'}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=ROOT.parent/'BrandLens_Hackathon_Project.zip')
    args=parser.parse_args()
    manifest=json.loads((ROOT/'marketplace.json').read_text())
    assert sum(s.get('entrypoint') is True for s in manifest['skills'])==1
    for skill in manifest['skills']:
        folder=(ROOT/skill['path']).resolve()
        assert folder.is_relative_to(ROOT)
        text=(folder/'SKILL.md').read_text(encoding='utf-8-sig')
        assert text.startswith('---\n') and '\nname:' in text and '\ndescription:' in text
    for name in ['brandlens-demo','sample-audit-good','sample-audit-weak']:
        validate_report(json.loads((ROOT/'examples'/f'{name}.json').read_text()))
    output=args.output.resolve();output.parent.mkdir(parents=True,exist_ok=True)
    kept=[]
    with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for path in sorted(ROOT.rglob('*')):
            rel=path.relative_to(ROOT)
            if not path.is_file() or path.is_symlink() or path==output:continue
            if any(part in EXCLUDED for part in rel.parts):continue
            if path.name in {'.env','.DS_Store'} or path.suffix in {'.zip','.pyc','.pyo','.log','.tmp'}:continue
            z.write(path, 'brand-ai-readiness-marketplace/'+rel.as_posix());kept.append(rel.as_posix())
    assert output.stat().st_size <= 50_000_000, 'Archive exceeds the Adobe 50 MB limit'
    with zipfile.ZipFile(output) as z:
        assert z.testzip() is None
    print(json.dumps({'archive':str(output),'files':len(kept),'bytes':output.stat().st_size,'max_bytes':50_000_000,'valid':True}))

if __name__=='__main__':main()
