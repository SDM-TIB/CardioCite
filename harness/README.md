# CardioCite Harness

[AGENTS.md](AGENTS.md) defines Luna’s persona, evidence rules, writing skill selection and chat routing. The [loader](agent_prompt.py) reads these sections at startup. The research prompt combines the persona and evidence rules with the available skill descriptions. The reader instructions go into the task alongside the question and retrieved pages. The web planner receives only the persona and routing instructions.

## Command line

Run one question against the [open example](../examples/euae049/) or an authorized SQLite corpus. Use a
trusted corpus and an endpoint approved to receive the question, page text and
images. This research tool does not validate clinical recommendations.

## Setup

From the repository root on Linux with Python 3.12 and SQLite FTS5, run

```sh
python3.12 -m venv .venv-harness
. .venv-harness/bin/activate
python -m pip install -r harness/requirements.lock.txt
```

Keep the hidden `.agents/skills` directory with the harness. The corpus needs
`families`, `documents`, `pages` and `page_ocr` as described in
[corpus.py](agent/harness/corpus.py). Search includes documents with
`type='guideline'`. Supply the corresponding page images at absolute paths
or relative to the harness directory or database directory.

## Check retrieval

```sh
python harness/run.py --corpus /path/to/corpus.sqlite --socket /path/to/search.sock \
  --search-only 'congenital heart'
```

This returns ranked page IDs and scores without requesting an answer. The
harness searches only through the [late-interaction service](../pipeline/embeddings/)
for the same corpus. Start it first and pass its socket with `--socket` or
`CC_SEARCH_SOCKET`. Without it, the CLI stops with an error. The Unix socket must send
`READY` followed by a newline and accept one JSON request per line with
`query` and `k`. See [retrieval.py](agent/harness/retrieval.py) for ranking
formats. A socket failure will not switch to local search.

## Ask a question

Choose one backend. Use an image and tool capable model. Only the selected backend receives inputs. A remote model may receive questions, page text, images and tool results and may incur costs. Check the rights for your sources. Keep credentials outside version control.

### Local model

Start a Chat Completions server on your own machine. Set `CC_LOCAL_API_KEY` only if that server requires authentication.

```sh
export CC_PROVIDER=local
export CC_ENDPOINT=http://127.0.0.1:8000/v1
export CC_MODEL=your-local-model-id
```

### OpenRouter

Set `CC_API_KEY` through a secret manager or your shell. This option selects the OpenRouter endpoint explicitly.

```sh
export CC_PROVIDER=openrouter
export CC_MODEL=provider/model-id
```

### Vertex AI

Install the optional authentication dependency. Configure [Application Default Credentials](https://cloud.google.com/docs/authentication/provide-credentials-adc) for your project. Choose a Gemini model supporting streaming, function calls, images and the requested thinking configuration. The default location is global. Use `CC_VERTEX_LOCATION` to select a supported region.

```sh
python -m pip install -r harness/requirements-vertex.txt
export CC_PROVIDER=vertex
export GOOGLE_CLOUD_PROJECT=your-project-id
export CC_MODEL=your-vertex-model-id
```

### Other compatible endpoints

The default `CC_PROVIDER=compatible` accepts a Chat Completions API base URL in `CC_ENDPOINT`, a model ID in `CC_MODEL` and an explicit `CC_API_KEY`. Local and OpenRouter modes use the Qwen-Agent adapter. Vertex uses native function calls. Both use the shared research loop, tools, skill catalogue and citation checks.

### Run a question

Build the example once from the repository root. The optional flag allows consensus statements in local search, page access and citations. The default remains restricted to guidelines. Start the [late-interaction service](../pipeline/embeddings/README.md) for the example first. The [notebook](../notebooks/CardioCite.ipynb) also covers late-interaction embeddings.

```sh
python examples/euae049/example.py --out build/euae049
python -m pipeline.embeddings.serve --example examples/euae049 --socket build/euae049/search.sock &
python harness/run.py --corpus build/euae049/corpus.sqlite --socket build/euae049/search.sock \
  --include-statements 'What does the graphical abstract cover? Cite the relevant page.'
```

Standard output contains one JSON result. An `answered` result includes
claims linked to page IDs and source metadata. An `insufficient` result
indicates abstention. Both exit successfully. Errors produce a nonzero exit
code. Diagnostics go to standard error. Check cited pages independently
before using an answer.
