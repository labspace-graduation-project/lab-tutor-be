# 012 - Qwen checkpoint 70 live inference

- Date: 2026-12-10
- Type: Milestone

## Summary

The local evaluation service loaded the Colab checkpoint 70 LoRA adapter with the pinned Qwen3 base revision on a CUDA runtime. Its `POST /v1/hints` endpoint generated a Thai Level 1 hint for a synthetic maximum-in-array scenario.

## Context

The two adapter files were downloaded individually from Google Drive after the archive download failed. The checkpoint's saved chat template matched the pinned tokenizer's template byte for byte. The exported system prompt matched the local training data's system message verbatim.

## Outcome / Next steps

The smoke check used a Windows RTX 3050 Laptop GPU with the notebook's NF4 configuration. For the all-negative array scenario, the hint asked the learner to reason about initializing the maximum to zero and supplied no solution code. This verifies loading and generation for one synthetic scenario. Broader hint-quality evaluation, the mapping from four notebook levels to three application levels, and student API integration remain open.
