"""Rebuild the frozen full-page embedding channel from authorized local renders."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import socketserver

import numpy as np
if __package__:
    from .replay import inputs
else:
    from replay import inputs

CONFIG = json.loads((Path(__file__).resolve().parents[1] / "pipeline/embeddings/models.json").read_text())
MODEL = CONFIG["model_id"]
REVISION = CONFIG["revision"]


def encoder(model_id=MODEL, revision=REVISION, device=CONFIG['device'], seed=CONFIG['seed']):
    import torch
    from sentence_transformers import MultiVectorEncoder
    torch.manual_seed(seed)
    return MultiVectorEncoder(model_id, revision=revision, device=device,
                              model_kwargs={'dtype': torch.bfloat16, 'attn_implementation': 'sdpa'}).eval()


def encode(model, items, *, queries=False):
    method = model.encode_query if queries else model.encode_document
    # The model applies [Q] and [D] via its native methods.
    vectors = method(items, batch_size=1 if queries else 2, convert_to_numpy=True, show_progress_bar=False)
    if len(vectors) != len(items):
        raise ValueError('Embedding count mismatch')
    for v in vectors:
        vec = np.asarray(v, dtype=np.float16)
        if vec.ndim != 2 or vec.shape[1] != 128 or not len(vec) or not np.isfinite(vec).all():
            raise ValueError('Invalid token vectors')
        yield vec


def build(model, images, index, pages):
    from PIL import Image
    index.mkdir(parents=True, exist_ok=False)
    keys = list(pages)
    for start in range(0, len(keys), 2):
        rgb = []
        for pid in keys[start:start + 2]:
            source = (images / (pid + '.webp')).read_bytes()
            if hashlib.sha256(source).hexdigest() != pages[pid]:
                raise ValueError(f'Unexpected render for {pid}')
            with Image.open(io.BytesIO(source)) as im:
                rgb.append(im.convert('RGB'))
        for i, v in enumerate(encode(model, rgb), start):
            np.save(index / f'{i}.npy', v)
    (index / 'manifest.json').write_text(json.dumps([REVISION, list(pages.items())]))


def maxsim(questions, documents):
    """Study reduction order. At most 12 queries and 24 pages per matrix product."""
    ends = np.cumsum([0] + list(map(len, documents)))
    offsets = np.cumsum([0] + list(map(len, questions)))
    block = np.concatenate(documents).astype(np.float32).T
    query = np.concatenate(questions).astype(np.float32)
    best = np.maximum.reduceat(query @ block, ends[:-1], axis=1)
    return np.add.reduceat(best, offsets[:-1], axis=0)


def rank(scores, pages):
    # Duplicate pages contribute once, using their best score.
    if not np.isfinite(scores).all():
        raise ValueError('Invalid score')
    best = {}
    for i, ((pid, sha), value) in enumerate(zip(pages.items(), scores, strict=True)):
        candidate = (-float(value), pid, i)
        if sha not in best or candidate < best[sha]:
            best[sha] = candidate
    return [best[h][2] for h in sorted(best, key=lambda h: (best[h][0], h))]


def search(model, docs, texts):
    vectors = list(encode(model, texts, queries=True))
    for start in range(0, len(vectors), 12):
        batch = vectors[start:start + 12]
        yield from np.hstack([maxsim(batch, docs[i:i+24]) for i in range(0, len(docs), 24)])


def serve(path, model, docs, pages, *, socket_owner=None):
    class PrivateSocket(socketserver.UnixStreamServer):
        def server_bind(self):
            super().server_bind()
            # Configure permissions before server_activate starts accepting clients.
            try:
                path.chmod(0o600)
                if socket_owner is not None:
                    os.chown(path, socket_owner, -1)
            except Exception:
                path.unlink(missing_ok=True)
                raise

    ids = list(pages)
    class Handler(socketserver.StreamRequestHandler):
        def handle(self):
            self.wfile.write(b'READY\n')
            while line := self.rfile.readline(65537):
                msg = json.loads(line)
                k, query = msg['k'], msg['query']
                if not isinstance(query, str) or not query.strip() or type(k) is not int or not 1 <= k <= 100:
                    return
                scores = next(search(model, docs, [query]))
                hits = [[ids[i], float(scores[i])] for i in rank(scores, pages)[:k]]
                self.wfile.write((json.dumps(hits) + '\n').encode())
    with PrivateSocket(str(path), Handler) as server:
        try:
            server.serve_forever()
        finally:
            path.unlink(missing_ok=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--index', type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--images', type=Path, help='Build a new private index')
    mode.add_argument('--output', type=Path, help='Write a new test ranking TSV')
    mode.add_argument('--socket', type=Path, help='Serve one local client at a time')
    args = parser.parse_args()
    pages, questions = inputs()
    if args.images:
        build(encoder(), args.images, args.index, pages)
    else:
        metadata = json.loads((args.index / 'manifest.json').read_text())
        if metadata != [REVISION, [list(item) for item in pages.items()]]:
            raise ValueError('Index does not match model and page order')
        docs = [np.load(args.index / f'{i}.npy', allow_pickle=False) for i in range(len(pages))]
        model = encoder()
        if args.socket:
            serve(args.socket, model, docs, pages)
        else:
            with args.output.open('x') as out:
                results = search(model, docs, [q['question'] for q in questions])
                for q, scores in zip(questions, results, strict=True):
                    print(q['question_id'], *rank(scores, pages), sep='\t', file=out)
