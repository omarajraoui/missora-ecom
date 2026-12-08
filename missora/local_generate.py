#!/usr/bin/env python3
"""Generate a local draft from an offer JSON, optionally compile existing templates."""
import argparse
import json
import os
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('offer', type=Path, help='JSON: title, company, description, location, url')
    parser.add_argument('--pdf', action='store_true', help='Compile PDF with pdflatex')
    parser.add_argument('--profile', type=Path, default=ROOT / 'data/truth.json')
    args = parser.parse_args()
    os.chdir(ROOT)
    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / '.env')
    except ImportError:
        pass
    os.environ['LLM_PROVIDER'] = 'ollama'
    try:
        if args.pdf and not shutil.which('pdflatex'):
            raise RuntimeError('pdflatex absent. Installer TeX Live (voir LOCAL_SETUP.md), ou omettre --pdf.')
        offer = json.loads(args.offer.read_text(encoding='utf-8'))
        if not isinstance(offer, dict) or any(not isinstance(offer.get(k), str) or not offer[k].strip()
                                             for k in ('title', 'company', 'description')):
            raise ValueError('Offre invalide: title, company et description non vides requis.')
        truth = json.loads(args.profile.read_text(encoding='utf-8'))
        from src.generator import generate_with_claude
        from src.compiler import compile_cv, compile_letter
        # Keep the actual Paris base, independent of the client's city.
        truth['profile']['addresses'] = {}
        truth['profile']['locations'] = {}
        print('Génération locale: analyse, expériences, puis lettre…', flush=True)
        inspo = generate_with_claude(offer, truth)
        for warning in inspo.get('_validation_warnings', []):
            print(f'Avertissement : {warning}', flush=True)
        from datetime import datetime
        output = ROOT / 'output' / datetime.now().strftime('local_%Y%m%d_%H%M%S_%f')
        output.mkdir(parents=True)
        path = output / 'summary.json'
        path.write_text(json.dumps(inspo, ensure_ascii=False, indent=2), encoding='utf-8')
        print(f'Brouillon à relire : {path}')
        if args.pdf:
            cv = compile_cv(truth, inspo['analysis'], inspo['adapted_bullets'], str(output / 'cv'))
            letter = compile_letter(inspo['letter'], truth, str(output / 'letter'), offer_analysis=inspo['analysis'])
            print(f'CV : {cv}\nLettre : {letter}')
        return 0
    except (RuntimeError, ValueError, OSError) as exc:
        print(f'Erreur : {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
