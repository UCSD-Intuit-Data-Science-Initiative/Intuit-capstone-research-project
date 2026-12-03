# Replicating the Q1 results

This page lists every step needed to rerun the Q1 study and check the numbers against ours. LLM sampling is not deterministic (temperature 1.0, no seed, 4 parallel slots), so a rerun will not reproduce our traces exactly. A replication succeeds when its numbers fall inside the run-level intervals below. Everything else (data, families, grading, analysis) is deterministic and should match exactly.

## What you need

- Docker.
- llama.cpp `llama-server`. We used the Homebrew build, version 1.0.0, build 12359, commit `b1b770d90`; to match it exactly, build llama.cpp from source at that commit.
- A machine that can serve the models with 4 parallel slots of 32k tokens each. We used one MacBook Pro (Apple M4 Max, 64 GB) and have not tested other hardware.
- Time. On that machine the Qwen dataset (1,260 runs) took about 27 hours of running in total, and Gemma (1,260 runs) about 18 hours (`docs/q1_run_setup.md`).

## 1. Code, data and families (deterministic)

```bash
git clone https://github.com/UCSD-Intuit-Data-Science-Initiative/Intuit-capstone-research-project.git
cd Intuit-capstone-research-project/capstone-env
make build          # Docker image; Python packages pinned in requirements.lock
make data           # ConvFinQA at the pinned commit, checked against data/checksums.sha256
make family-check   # rebuilds the 7 families in memory; must report no differences
make test           # 1,449+ tests, including a gold-following agent over all 126 conversations
```

## 2. Model files

| Model | Hugging Face repo | File | Revision |
|---|---|---|---|
| Qwen 3.5 9B | `unsloth/Qwen3.5-9B-GGUF` | `Qwen3.5-9B-Q4_K_M.gguf` | `3885219b6810b007914f3a7950a8d1b469d598a5` (SHA-256 `03b74727a860a56338e042c4420bb3f04b2fec5734175f4cb9fa853daf52b7e8`; our file matches this revision) |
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

**Gemma 4 26B-A4B**, 10 repeats:

```bash
llama-server -m ~/models/gemma-4-26B-A4B-it-UD-Q4_K_M.gguf --jinja -np 4 -c 131072 -fa on \
  --host 127.0.0.1 --port 11438 --alias gemma4:26b-a4b          # in its own terminal
docker compose run --rm dev python -m capstone.cli run-families \
  --families data/families/smoke data/families/pilot --model llama-gemma4-26b \
  --models-config configs/local_gemma.yaml --k 10 --workers 4 --seconds-per-turn 1800 \
  --out results/gemma_k10
```

`run-families` resumes after an interruption: rerun it with the same `--out` folder, and saved runs are skipped.

The per-turn time limit is 1,800 seconds, and no run hit it on our machine (one Gemma run hit the 15-tool-call limit in a turn). On slower hardware, check the "Stops" table of the analysis report. Runs stopped by `time_limit` count as failures, which would make a replication look worse than it is.

## 4. Analysis

```bash
docker compose run --rm dev python scripts/analyze_q1.py \
  results/qwen_k10 results/gemma_k10 --out results/q1_replication.md
docker compose run --rm dev python scripts/q1_report_stats.py \
  results/qwen_k10 results/gemma_k10 --out results/q1_replication_stats.txt
docker compose run --rm dev python scripts/check_q1_runs.py \
  results/qwen_k10 results/gemma_k10 --out results/q1_replication_setup.md
docker compose run --rm dev python scripts/plot_q1.py \
  results/qwen_k10 results/gemma_k10 --out results/q1_figures
```

- `analyze_q1.py`: pass rates, intervals, failure types, mode and model comparisons (`docs/q1_analysis.md`).
- `q1_report_stats.py`: the per-version, per-turn and label counts the Results and Discussion quote, and F003 on its own (`docs/q1_report_stats.txt`).
- `check_q1_runs.py`: wall time, code commits, retries, stop reasons, and a check that every trace of a model saw the same prompt, tools, limits, model settings and family files (`docs/q1_run_setup.md`).
- `plot_q1.py`: the report's figures, drawn with `analyze_q1.py`'s loaders and estimators so each figure matches its table. It works with any number of repeats, and the same folders always give byte-identical files. It writes to `results/q1_figures/`, which git ignores, so only the code is in the repo.

The report's headline numbers leave out F003 (RNW-4 gives it two readings); they are the "Without F003" sections. The figures use the same set by default; `plot_q1.py --all-families` draws all seven.

## 5. What to expect

Our numbers (`docs/q1_analysis.md`). A rerun on the same conversations should fall inside the run-level interval; the family-level interval is wider because it also covers other families like ours.

Without F003 (the headline set, 108 conversations):

| Model | Metric | Ours | Run-level 95% interval | Family-level 95% interval |
|---|---|---:|---:|---:|
| Qwen 3.5 9B (k = 10) | pass^1 | 83.6% | 81.9–85.4 | 81.9–85.2 |
| | decision-only pass^1 | 85.6% | 84.0–87.2 | 83.9–87.2 |
| | pass^5 | 55.3% | — | 50.2–59.8 |
| | pass^10 | 38.0% | — | 31.5–42.6 |
| Gemma 4 26B-A4B (k = 10) | pass^1 | 93.1% | 92.0–94.1 | 91.9–94.4 |
| | decision-only pass^1 | 93.7% | 92.8–94.6 | 92.3–95.3 |
| | pass^5 | 84.9% | — | 81.1–88.1 |
| | pass^10 | 80.6% | — | 73.1–87.0 |

Qualitative results a replication should show:
- Version 1 (upfront) has the lowest pass rate for both models (without F003: Qwen 37.5%, Gemma 45.8%), almost entirely from over-escalation.
- Invalid approvals and unnecessary blocks are rare: at most one of each per model in our runs.
- Scripted and unscripted modes differ by a few points at most: scripting helps Qwen slightly (+3.5 points, 95% CI 0.0 to +7.2) and Gemma not at all (−2.4, −4.3 to −0.7).

## Our saved runs

The traces, labels and model configurations of the runs reported in Q1 are on the team's shared drive **[TODO: archive with checksums and link here]**. The three scripts run on those folders reproduce `docs/q1_analysis.md`, `docs/q1_report_stats.txt` and `docs/q1_run_setup.md` byte for byte, and `python -m capstone.cli grade <folder>` regrades them with identical labels.
