# Replicating the Q1 results

This page lists every step needed to rerun the Q1 study and check the numbers against ours. LLM sampling is not deterministic (temperature 1.0, no seed, 4 parallel slots), so a rerun will not reproduce our traces exactly. A replication succeeds when its numbers fall inside the run-level intervals below. Everything else (data, families, grading, analysis) is deterministic and should match exactly.

## What you need

- Docker.
- llama.cpp `llama-server`. We used the Homebrew build, version 1.0.0, build 12359, commit `b1b770d90`; to match it exactly, build llama.cpp from source at that commit.
- A machine that can serve the models with 4 parallel slots of 32k tokens each. We used one MacBook Pro (Apple M4 Max, 64 GB) and have not tested other hardware.
- Time. On that machine the Qwen dataset (1,260 runs) took about 27 hours of running in total, and Gemma (630 runs) took 9 hours.

## 1. Code, data and families (deterministic)

```bash
git clone https://github.com/UCSD-Intuit-Data-Science-Initiative/Intuit-capstone-research-project.git
cd Intuit-capstone-research-project/capstone-env
make build          # Docker image; Python packages pinned in requirements.lock
make data           # ConvFinQA at the pinned commit, checked against data/checksums.sha256
make family-check   # rebuilds the 7 families in memory; must report no differences
make test           # 1,447+ tests, including a gold-following agent over all 126 conversations
```

## 2. Model files

| Model | Hugging Face repo | File | Revision |
|---|---|---|---|
| Qwen 3.5 9B | `unsloth/Qwen3.5-9B-GGUF` | `Qwen3.5-9B-Q4_K_M.gguf` | not recorded for our runs **[TODO: add if known]** |
| Gemma 4 26B-A4B | `unsloth/gemma-4-26B-A4B-it-GGUF` | `gemma-4-26B-A4B-it-UD-Q4_K_M.gguf` | `c099eb48e663fd284577b04978a94ffccb261841` |

Put the files in `~/models/`.

## 3. Runs

Set `OLLAMA_API_KEY` to any value in `.env`; the local servers ignore it. Use `NO_LANGFUSE=1`, because Langfuse is optional.

**Qwen 3.5 9B**, 7 families × 9 versions × 2 modes × 10 repeats:

```bash
scripts/serve_local_qwen.sh llama                  # in its own terminal
docker compose run --rm dev python -m capstone.cli run-families \
  --families data/families/smoke data/families/pilot --model llama-qwen9b \
  --models-config configs/local_qwen.yaml --k 10 --workers 4 --seconds-per-turn 1800 \
  --out results/qwen_k10
```

`NO_LANGFUSE=1 scripts/run_local_qwen.sh llama 10` does the same, but it writes to a new dated folder on every call.

**Gemma 4 26B-A4B**, 5 repeats:

```bash
llama-server -m ~/models/gemma-4-26B-A4B-it-UD-Q4_K_M.gguf --jinja -np 4 -c 131072 -fa on \
  --host 127.0.0.1 --port 11438 --alias gemma4:26b-a4b          # in its own terminal
docker compose run --rm dev python -m capstone.cli run-families \
  --families data/families/smoke data/families/pilot --model llama-gemma4-26b \
  --models-config configs/local_gemma.yaml --k 5 --workers 4 --seconds-per-turn 1800 \
  --out results/gemma_k5
```

`run-families` resumes after an interruption: rerun it with the same `--out` folder, and saved runs are skipped.

The per-turn time limit is 1,800 seconds, and no run hit it on our machine. On slower hardware, check the "Stops" table of the analysis report. Runs stopped by `time_limit` count as failures, which would make a replication look worse than it is.

## 4. Analysis

```bash
docker compose run --rm dev python scripts/analyze_q1.py \
  results/qwen_k10 results/gemma_k5 --out results/q1_replication.md
```

## 5. What to expect

Our numbers (`docs/q1_analysis.md`). A rerun on the same conversations should fall inside the run-level interval; the family-level interval is wider because it also covers other families like ours.

| Model | Metric | Ours | Run-level 95% interval | Family-level 95% interval |
|---|---|---:|---:|---:|
| Qwen 3.5 9B (k = 10) | pass^1 | 83.5% | 81.8–85.2 | 81.9–84.8 |
| | decision-only pass^1 | 85.6% | 84.0–87.1 | 84.2–87.0 |
| | pass^5 | 56.6% | — | 51.2–61.2 |
| | pass^10 | 40.5% | — | 33.3–46.8 |
| Gemma 4 26B-A4B (k = 5) | pass^1 | 92.9% | 91.4–94.1 | 91.9–93.8 |
| | pass^5 | 84.9% | — | 80.2–88.1 |

Qualitative results a replication should show:
- Version 1 (upfront) has the lowest pass rate for both models (Qwen 35.7%, Gemma 42.9%), almost entirely from over-escalation.
- Invalid approvals and unnecessary blocks are rare: at most one of each per model in our runs.
- Scripted and unscripted modes do not differ reliably.

## Our saved runs

The traces, labels and model configurations of the runs reported in Q1 are on the team's shared drive **[TODO: archive with checksums and link here]**. `scripts/analyze_q1.py` run on those folders reproduces `docs/q1_analysis.md` byte for byte, and `python -m capstone.cli grade <folder>` regrades them with identical labels.
