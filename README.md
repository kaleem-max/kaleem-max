### Hi, I'm Kaleem

I build post-training pipelines, deterministic output verifiers, and local 4-bit inference setups for 4B-14B open-weight models. Most of my work focuses on keeping alignment reliable on single-GPU hardware and preserving factual/formatting constraints after quantization on 8 GB laptops.

#### Active Projects

- **[spanlock-dpo](https://github.com/kaleem-max/spanlock-dpo)** (`MIT`) - Post-training and verification harness for structured technical, academic, and ESL editing on `Qwen3-4B` and `Qwen3-14B`. Pairs a zero-dependency span/numeric verifier (661.8 docs/sec local CPU baseline) with a source-first repair diff builder, zero-inversion DPO pair miner, exact full-rank delta-W model souping, and ROCm/CUDA `llama.cpp` imatrix quantization scripts.
- **Qalam Thesis Studio** *(private)* - Offline Windows desktop application for deterministic OpenXML compilation, bilingual Urdu/Arabic academic typesetting, and Word/PDF export.

#### Engineering Notes & Baselines

- [Project summary and hardware benchmark matrix](https://kaleem-max.github.io/spanlock-dpo/)
- [Design notes: exact delta-W souping, source-first repair, and ROCm/HIP quantization](https://github.com/kaleem-max/spanlock-dpo/blob/main/docs/notes.md)
- [Hardware profiles: MI300X BF16, A100 Modal, H100 Spot, and 2xT4 QLoRA](https://github.com/kaleem-max/spanlock-dpo/tree/main/configs)
- [Local verifier baseline (120/120 clean pass, 120/120 corruption catch)](https://github.com/kaleem-max/spanlock-dpo/blob/main/results/local_verifier_baseline.json)
- [Local DPO pair mining baseline (240 pairs, 0 inversions)](https://github.com/kaleem-max/spanlock-dpo/blob/main/results/local_pair_mining_baseline.json)

#### Tools & Stack

<p>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://skillicons.dev/icons?i=py,pytorch,docker,linux,git,githubactions,ts,react,nodejs&theme=dark" />
    <source media="(prefers-color-scheme: light)" srcset="https://skillicons.dev/icons?i=py,pytorch,docker,linux,git,githubactions,ts,react,nodejs&theme=light" />
    <img alt="Python, PyTorch, Docker, Linux, Git, GitHub Actions, TypeScript, React, Node.js" src="https://skillicons.dev/icons?i=py,pytorch,docker,linux,git,githubactions,ts,react,nodejs&theme=dark" height="42" />
  </picture>
</p>

<details>
<summary>Post-training &amp; hardware focus</summary>

- **Training & Alignment:** PyTorch, TRL, PEFT, `bitsandbytes`, native BF16 LoRA SFT and RPO-DPO on single-GPU 80-192 GB accelerators (CUDA and AMD ROCm / MI300X), 4-bit NF4 QLoRA on 8-16 GB cards.
- **Inference & Quantization:** `llama.cpp` (`imatrix` calibration, full-vocab `--kl-divergence` vs `Q8_0`), vLLM, `uv`, Docker.

</details>

---

Contact: `k.kaleem.work@gmail.com`
