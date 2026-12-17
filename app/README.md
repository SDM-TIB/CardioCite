# Self-host Luna

Luna pairs a [React chat](chat/) with the [CardioCite research harness](../harness/). The server exposes search activity, cited pages and passage highlights. The self-hosted build uses local artwork and a single in-memory session worker. Video calls are disabled. The hosted service can use a different model and infrastructure.

## One open article

Run from the repository root with Docker Compose v2.

```sh
docker compose up --build
```

Visit [localhost:8080](http://127.0.0.1:8080) and search for **Graphical abstract**. The first result should open PDF page 2. Search uses CardioCite's [late-interaction service](#late-interaction-search), which starts with Luna and needs no credentials. It verifies and replays the [open article](../examples/euae049/) mounted read-only. No PDF is baked into the image. Stop the service with `docker compose down`.

## Local Qwen4

For an entirely local question and answer session, use a recent [llama-server](https://github.com/ggml-org/llama.cpp/tree/master/tools/server) build supporting Qwen4, multimodal inputs, tool calls and offline loading. On Linux, fetch the files once, start the server, then run Compose in another terminal. No model is downloaded by the standard web startup.

```sh
python3 app/local_qwen.py --download
python3 app/local_qwen.py --serve
```

```sh
docker compose -f compose.yaml -f compose.local.yaml up --build
```

The [launcher](local_qwen.py) verifies both UD-IQ4_XS shards and the F16 vision projector from [Unsloth's pinned Qwen4-35B-A3B conversion](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/tree/3260a77d6f04ad2a5b227b1915b6a1d148140fad). It stores them outside Git under `~/.cache/cardiocite/`. The Linux overlay shares the host network so the app and model can each bind to loopback, on ports 8080 and 8081. For a different existing server, see the [CLI settings](../harness/README.md#local-model). A quantized deployment may score differently from the published evaluation.

### Sizing for a prepared corpus

These are engineering estimates for one concurrent question. They are not minimums established by a hardware benchmark. Context length, image count, model build, cache precision and CPU offload affect peak usage.

| Use | Starting point | Trade-off |
|---|---|---|
| Late-interaction search, open PDF | GPU for the 9B encoder, or a CPU with efficient BF16 support and sufficient RAM | Search only |
| Local Qwen4 and GPU image search together | [RTX 5090](https://www.nvidia.com/en-us/geforce/graphics-cards/50-series/rtx-5090/) with 32 GB VRAM and 64 GB RAM, or separate GPUs | Start the encoder first, then fit Qwen to remaining VRAM. Offload is still needed. |

For the 32 GB RAM configuration, try `python3 app/local_qwen.py --serve --ctx-size 16384` after downloading the files. This reduces context memory relative to the 65,536-token default. For example, if 18 GiB of weights fit on the GPU, roughly 13 GiB of the 30.67 GiB checkpoint remain on the host before runtime overhead. Check peak memory and prompt length on your machine. Leave the 9B encoder off for this configuration. Running it on CPU adds its weights to system RAM.

The three Qwen files total 32.94 GB (30.67 GiB) on disk. File size differs from GPU residency. The [retrieval checkpoint](https://huggingface.co/perplexity-ai/pplx-embed-v2-late-9b/tree/e6f9fd05b69356dec68b9b15443d3e963f3d2c09) stores about 8.39 billion parameters. At two bytes per parameter the BF16 weight estimate alone is 15.6 GiB. Additional memory is needed for runtime buffers and the answer model's context. Try fewer GPU layers with `--gpu-layers` if needed. A shorter `--ctx-size` can exclude long evidence packets. These estimates exclude the three-reader OCR build.

## Late-interaction search

The default stack scores the 36 stored page matrices with a fresh query embedding. Initial setup downloads the pinned 9B encoder. The GPU service needs NVIDIA Container Toolkit. Use Compose 2.24.4 or newer for overlays using `!reset`.

```sh
docker compose up --build
```

Perplexity states that `pplx-embed-v2-late-0.6b` shares the embedding space of the 9B model and can query an index built with it ([model card](https://huggingface.co/perplexity-ai/pplx-embed-v2-late-0.6b)). The page index must always be built with the 9B model. The study encoded queries with the 9B model, and the reported results apply to that setting only.

To reserve the GPU for the answer model, use the CPU query override and local Qwen together on Linux. Use a CPU with efficient BF16 support and sufficient RAM.

```sh
docker compose -f compose.yaml -f compose.cpu-search.yaml -f compose.local.yaml up --build
```

For the full collection, follow the [study pipeline](../pipeline/). Stop any overlay stack using the same file list with `down` in place of `up --build`.

## Other answer providers

Select one endpoint. Set secrets in the invoking environment. The service never switches providers automatically. External services can receive the question, context, page text and images. Confirm processing rights and pricing before enabling them.

- **OpenRouter**. Set `CC_PROVIDER=openrouter`, `CC_MODEL` and `CC_API_KEY`, then run `docker compose up --build`.
- **Vertex AI**. Set `GOOGLE_CLOUD_PROJECT`, `CC_MODEL`, and `GOOGLE_APPLICATION_CREDENTIALS` to a local ADC file readable by container UID 1000. Set `CC_VERTEX_LOCATION` if needed. Run `docker compose -f compose.yaml -f compose.vertex.yaml up --build`.
- **Other Chat Completions servers**. Set `CC_PROVIDER=compatible`, `CC_ENDPOINT`, `CC_MODEL` and `CC_API_KEY` as described in the [harness guide](../harness/README.md). Run `docker compose up --build`.

## Restricted environments

Pre-stage container images, dependencies, authorized documents and model weights on an approved system. For the cached example encoder use `HF_HUB_OFFLINE=1 CC_SEARCH_NETWORK=none` with the late-interaction command above. After provisioning, use `up --no-build --pull never`. The study search container already runs without a network. Keep the editor, caption endpoint and answer server inside the authorized boundary. Verify outbound restrictions at the host or network level. A loopback listener alone does not enforce isolation.

This configuration is for local research. Do not enter patient records. Before wider deployment review access controls, retention, consent, licensing and the [privacy notice](web/privacy.html). Read the [third-party notices](../THIRD_PARTY.md) and [ethics statement](../ETHICS.md).
