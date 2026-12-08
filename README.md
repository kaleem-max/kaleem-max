<p align="center">
  <img
    src="./assets/banner.png"
    alt="Kaleem. I build small AI tools that run on ordinary laptops. Careful small models. Urdu and Arabic documents. قلم. Qalam. The pen."
    width="100%"
  />
</p>

I'm Kaleem. I build small AI tools that run on ordinary laptops. My own has 8 GB of RAM. Shrinking a model to fit a machine like that usually makes it sloppier, so most of my work is about keeping it careful: numbers stay right and formatting stays intact.

I also build tools for Urdu and Arabic academic writing, because getting both scripts into one properly formatted Word document is harder than it should be.

[What I'm building](#what-im-building) · [Recent activity](#recent-activity) · [Engineering notes](#engineering-notes) · [Contact](#contact)

## What I'm building

<table>
  <tr>
    <td width="50%" valign="top">
      <strong><a href="https://github.com/kaleem-max/spanlock-dpo">spanlock-dpo</a></strong> (MIT)<br /><br />
      Tools for training 4B to 14B open language models so edits stay faithful to the source text. A rule-based checker confirms that inline citations, numbers, currencies, and ordinals survive every edit, and a pair builder turns model outputs into training pairs without letting broken answers win.<br /><br />
      Tested on a 120-case synthetic suite on my 8 GB laptop CPU: 120/120 clean passes, 120/120 broken edits caught at 661.8 docs/sec, and 240 training pairs built with 0 rule violations. Status: working locally, multi-GPU benchmarks planned.
    </td>
    <td width="50%" valign="top">
      <strong>Qalam Thesis Studio</strong> (private)<br /><br />
      An offline Windows desktop app that turns Urdu and Arabic thesis drafts into properly formatted Word and PDF documents. Built for bilingual right-to-left academic formatting so writers do not have to fight broken layout across two scripts after export.<br /><br />
      Everything runs locally on Windows with no cloud dependency. Status: private, in active development.
    </td>
  </tr>
</table>

## Recent activity

<!-- ACTIVITY:START -->
- [spanlock-dpo](https://github.com/kaleem-max/spanlock-dpo/commit/bb9ea0f): add rocm bf16 preflight script, update docs links, and extend ci (Dec 8)
- [spanlock-dpo](https://github.com/kaleem-max/spanlock-dpo/commit/f5d0526): add zero-inversion dpo pair miner and unit tests (Dec 8)
- [spanlock-dpo](https://github.com/kaleem-max/spanlock-dpo/commit/65260d4): add live project page link to readme (Dec 7)
- [spanlock-dpo](https://github.com/kaleem-max/spanlock-dpo/commit/5bb3152): add readme, design notes, minimal project page, and github actions ci (Dec 7)
- [spanlock-dpo](https://github.com/kaleem-max/spanlock-dpo/commit/c9241d7): add 120-case synthetic eval fixture, baseline run, and unit tests (Dec 7)
<!-- ACTIVITY:END -->

<sub>Updated automatically once a day from my public engineering repositories.</sub>

## Engineering notes

<details>
<summary>Design notes and test results</summary>

- [Project summary and benchmark matrix](https://kaleem-max.github.io/spanlock-dpo/): Overview of the editing problem, local CPU test numbers, and the planned table of GPU runs.
- [Design notes](https://github.com/kaleem-max/spanlock-dpo/blob/main/docs/notes.md): Explains how multiple adapter updates are blended without losing accuracy, why repair prompts drop the broken draft so the model stops echoing its own mistakes, and how 4-bit compression is checked against an 8-bit baseline in `llama.cpp`.
- [Hardware profiles](https://github.com/kaleem-max/spanlock-dpo/tree/main/configs): Training configs for AMD MI300X, A100, H100, and 2xT4 machines (all GPU runs are planned and not yet benchmarked).
- [Local verifier baseline](https://github.com/kaleem-max/spanlock-dpo/blob/main/results/local_verifier_baseline.json): Full breakdown of the 120 clean cases and 120 corrupted cases tested on a 12-core laptop CPU (4,800 total checks, 1.51 ms average per document).
- [Local DPO pair mining baseline](https://github.com/kaleem-max/spanlock-dpo/blob/main/results/local_pair_mining_baseline.json): DPO is a way of teaching a model which of two answers is better; this run built 240 preference pairs from 120 prompts with 0 broken answers promoted, including 30 cases where a plain score would have picked the wrong edit.

**Training and compression focus**

- LoRA fine-tuning (small add-on weight updates instead of retraining the full model) in 16-bit BF16 on single 80 GB to 192 GB CUDA and ROCm GPUs, and 4-bit QLoRA on 8 GB to 16 GB cards.
- Importance-matrix 4-bit quantization in `llama.cpp`, measured against an 8-bit reference before running on 8 GB laptops.

</details>

## Tools

Python, PyTorch, TRL and PEFT, llama.cpp, ROCm and CUDA, vLLM, TypeScript, React, Docker, Git, GitHub Actions.

## Contact

Email: `k.kaleem.work [at] gmail [dot] com`

Project notes: [kaleem-max.github.io/spanlock-dpo](https://kaleem-max.github.io/spanlock-dpo/). Or open an issue on any of my public repositories.
