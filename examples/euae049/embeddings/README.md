# Page embeddings

[tokens.npy](tokens.npy) contains 56,412 vectors from the 36 full pages of [Lenarczyk et al. (2024)](https://doi.org/10.1093/europace/euae049). The study used the [pinned Perplexity encoder](https://huggingface.co/perplexity-ai/pplx-embed-v2-late-9b/tree/e6f9fd05b69356dec68b9b15443d3e963f3d2c09) with BF16 inference. These are the original 128-dimensional FP16 vectors, copied byte for byte from the late-interaction image index in PDF page order. Figure crops and other publications are excluded.

[mapping.json](mapping.json) links every page ID to its WebP SHA-256, original zero-based index position and half-open row range in the exported array. The page-level checksum covers the contiguous FP16 vector bytes in C order. The top-level checksums cover the complete original and exported NumPy files, including their headers.

Run from this directory with NumPy installed to verify each page.

```python
import hashlib
import json
from pathlib import Path

import numpy as np

index = json.loads(Path("mapping.json").read_text())
assert hashlib.sha256(Path("tokens.npy").read_bytes()).hexdigest() == index["tokens_sha256"]
vectors = np.load("tokens.npy", mmap_mode="r", allow_pickle=False)
assert vectors.shape == (56412, 128) and vectors.dtype == np.float16
assert len(index["pages"]) == 36
cursor = 0
for page in index["pages"]:
    assert cursor == page["start"] < page["stop"]
    block = vectors[cursor:page["stop"]]
    assert hashlib.sha256(block.tobytes()).hexdigest() == page["sha256"]
    cursor = page["stop"]
assert cursor == len(vectors)
```

For MaxSim retrieval, compute the dot products between each encoded query token and all vectors in one page, take the maximum for each query token and sum these maxima in FP32. Ranking only these 36 pages uses a smaller candidate pool than the benchmark.
