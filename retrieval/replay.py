"""Recompute the page-image test results from full rankings, with no network or model."""
import argparse
import csv
from collections import Counter
import math
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent


def inputs():
    with (HERE / 'pages.tsv').open() as source:
        pages = dict(csv.reader(source, delimiter='\t'))
    with (HERE.parent / 'benchmark/test.csv').open(encoding='utf-8-sig', newline='') as source:
        questions = list(csv.DictReader(source))
    return pages, questions


def evaluate(path):
    pages, questions = inputs()
    ids = list(pages)
    unique = set(pages.values())
    results = {}
    if len(pages) != 2415 or len(unique) != 2392:
        raise ValueError('Unexpected page manifest')
    with path.open() as stream:
        for line in stream:
            qid, *indices = line.split()
            indices = list(map(int, indices))
            if qid in results or not indices or min(indices) < 0 or max(indices) >= len(ids):
                raise ValueError(f'Invalid row for {qid}')
            order = [pages[ids[i]] for i in indices]
            if len(order) != len(unique) or set(order) != unique:
                raise ValueError(f'Incomplete or repeated images for {qid}')
            results[qid] = {sha: position for position, sha in enumerate(order, 1)}
    if len(questions) != 112 or set(results) != {q['question_id'] for q in questions}:
        raise ValueError('Question IDs differ from test set')
    rows = []
    for q in questions:
        qid = q['question_id']
        refs = {pages[p] for p in q['reference_pages'].split(' | ') if p}
        if bool(refs) != (q['answerable'] == 'True'):
            raise ValueError(f'Check reference pages for {qid}')
        if refs:
            ranks = sorted(results[qid][h] for h in refs)
            recall = [sum(r <= k for r in ranks) / len(ranks) for k in (1, 3, 10)]
            rows.append((qid, q['complexity'], ' '.join(map(str, ranks)), *recall, 1 / ranks[0]))
    if Counter(row[1] for row in rows) != {'Complex': 65, 'Non-complex': 27}:
        raise ValueError('Unexpected answerable subset')
    return rows


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rankings', type=Path, default=HERE / 'rankings.tsv')
    parser.add_argument('--output', type=Path, help='Create a new per-question CSV')
    args = parser.parse_args()
    rows = evaluate(args.rankings)
    print('Group          n     R@1     R@3    R@10     MRR')
    for group in ('All', 'Complex', 'Non-complex'):
        subset = [r for r in rows if group == 'All' or r[1] == group]
        scores = [mean(r[i] for r in subset) for i in range(3, 7)]
        print(f'{group:12} {len(subset):3}', *(f'{x:7.4f}' for x in scores))
        if group == 'All' and args.rankings == HERE / 'rankings.tsv':
            expected = (0.5108695652173914, 0.842391304347826, 0.9565217391304348, 0.7134149912825543)
            if not all(math.isclose(x, y, abs_tol=1e-12) for x, y in zip(scores, expected)):
                raise ValueError('Archived ranking results changed')
    if args.output:
        with args.output.open('x', newline='') as target:
            out = csv.writer(target)
            out.writerow(['question_id', 'complexity', 'ranks', 'R@1', 'R@3', 'R@10', 'RR'])
            out.writerows(rows)
