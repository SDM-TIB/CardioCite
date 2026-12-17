# Full-page late interaction

Install compatible GPU builds of PyTorch and torchvision first. See the [study environment](../../retrieval/README.md). Run from the repository root.

```sh
python -m pip install -r pipeline/embeddings/requirements.txt
python -m pipeline.embeddings --work /private/work
```

The [configuration](models.json) sets the checkpoint, revision, seed and device. An optional `--models path.json` selects another configuration for an isolated build. The checkpoint must support multi-vector document and query encoding with 128-dimensional vectors. Initial use may download weights.

The runner orders `merged.jsonl` by page identifier and embeds the full RGB images in pairs using [the retrieval encoder](../../retrieval/search.py). It saves private FP16 token matrices in `index/<row>.npy` and records settings and ordered image digests under `index/`. A successful build writes `manifest.json` last. The frozen search uses page images alone. Captions, question labels and OCR text do not enter these vectors.

For the study inputs, use the [retrieval commands](../../retrieval/README.md) with the resulting index to encode queries and score documents by MaxSim. The study command checks the exact page identifiers, raster file hashes, order and model revision before ranking. A custom collection produces its own index and cannot be scored against the frozen study manifest.

## Search a custom collection

Build both `corpus.sqlite` and `index/` in the same private work directory. On Linux, run the following in the embedding environment with the GPU accessible.

```sh
python -m pipeline.embeddings.serve --work /private/work --socket /private/work/search.sock
```

The server reads the encoder settings saved at build time. It checks the revision, ordered page identifiers, raster hashes, dimensions and finite FP16 values against the local files before starting. Use trusted local indexes only. The server handles one client at a time. In a second terminal with [harness dependencies](../../harness/README.md) installed, run

```sh
python harness/run.py --corpus /private/work/corpus.sqlite --socket /private/work/search.sock --search-only 'What is a Class I recommendation?'
```

This command uses the query encoder and returns ranked page identifiers. To generate an answer, configure the harness credentials and omit `--search-only`. Stop the local server with Ctrl+C to release GPU memory. The offline checks in `python -m unittest pipeline.embeddings.test_serve` exercise a socket round trip with synthetic vectors and reject inconsistent inputs.

## Query the open article

You can serve the [36 released page matrices](../../examples/euae049/embeddings/) directly. No page encoding or OCR is needed. A text query requires the pinned query encoder. The GPU is the default device. The server verifies the PDF and page identities, vector slices, hashes and encoder revision. Run these commands from the repository root in the embedding environment with a fresh output directory.

```sh
python examples/euae049/example.py --out build/open-search
python -m pipeline.embeddings.serve --example examples/euae049 --socket build/open-search/search.sock
```

Once the socket exists, use a second terminal in the harness environment under the same user account.

```sh
python harness/run.py --corpus build/open-search/corpus.sqlite --socket build/open-search/search.sock --search-only 'graphical abstract'
```

Use a new socket path in a private directory. The socket uses mode `0600`. A privileged container can pass `--socket-owner 1000` to grant access to a client running as UID 1000. That user also needs directory traversal permission. A single client can send repeated queries until it closes the connection. Stop the service when finished. To test without a GPU, run the [offline notebook](../../notebooks/CardioCite.ipynb).


## Cache and device settings

The embedding image disables Hugging Face telemetry. Building a new index can download model files. The query service in `--work` mode defaults to `HF_HUB_OFFLINE=1` and uses the model cache populated by the build. Mount the same cache at startup. If the checkpoint is missing, populate the cache on an authorized machine first. The article example allows an initial download unless you set `HF_HUB_OFFLINE=1` explicitly. These flags control Hugging Face Hub access, independently of any language model endpoint.

For CPU query encoding, use a CPU-compatible PyTorch installation and append `--device cpu` to the server command. The encoder still uses BF16 weights. It requires substantial RAM and compatible CPU operations. Query latency and numerical results can vary across devices.
