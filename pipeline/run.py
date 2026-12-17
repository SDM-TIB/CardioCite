"""Orchestrate one stage or the complete build, with isolated GPU environments."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

STAGES = ('pages', 'ocr', 'captions', 'corpus', 'embeddings')
ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=(*STAGES, 'all'), default='all', nargs='?')
    parser.add_argument('--input', type=Path, default=Path('pipeline/input'))
    parser.add_argument('--work', type=Path, default=Path('pipeline/work'))
    parser.add_argument('--mode', choices=('study', 'custom'), default='study')
    args = parser.parse_args()
    work = args.work.resolve()
    for stage in STAGES if args.stage == 'all' else [args.stage]:
        python = os.getenv('PIPELINE_' + stage.upper() + '_PYTHON', sys.executable)
        command = [python, '-m', 'pipeline.' + stage, '--work', str(work)]
        if stage == 'pages':
            command.extend(['--input', str(args.input.resolve()), '--mode', args.mode])
        subprocess.run(command, cwd=ROOT, check=True)


if __name__ == '__main__':
    main()
