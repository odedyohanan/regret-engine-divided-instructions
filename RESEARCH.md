# What the papers taught us

Read for ideas to reuse, not to reproduce.

| Source | Idea | What we did with it |
|---|---|---|
| [Li, Fox, Goodman 2024](https://arxiv.org/abs/2402.17879) | Box's loop with LLMs: one proposes probabilistic programs, another criticises them, repeat | The agent writes programs, the engine runs them, a reviewer criticises (`critic`) |
| [Wahl et al. 2026, ModelSMC](https://arxiv.org/abs/2602.18266) | Treat the model itself as unknown: keep many candidates, weight each by how well it explains data | Every answer needs at least two rival programs, and their disagreement is reported. **Not adopted:** the weighting. It needs data to score models, and a personal claim offers one or two facts |
| [Farhang et al. 2026, AgentBayes](https://alexfarhang.github.io/agentbayes) (project page; preprint not read) | An explorer and a modeller; bulk data stays outside the LLM's context and is reached through tools | Pages are stored outside the context. The agent asks for passages. **Not adopted:** two separate agents; one was enough to start |
| [Cao et al. 2026, AuditForecast](https://aclanthology.org/2026.findings-emnlp.1608/) | Commit to a quantitative model first, then search for what it needs. In their ablation this took 11.7 searches instead of 23.9, with better forecasts | "Sketch a program early, then look up only inputs that move the answer". **Not adopted:** multiplying odds by factors the LLM picks, since those numbers would be ungrounded |
| [Einy et al. 2025, Sentence to Model](https://doi.org/10.1145/3722212.3725134) (**not read**: the site blocks scripts; only its title and a third-party summary seen) | Budget-aware choice of which data to collect | `influence` tells the agent which unknown is worth a search |

Related work we looked for ourselves:

| Source | Idea | Use here |
|---|---|---|
| [Wong et al. 2025, Model Synthesis Architecture](https://arxiv.org/abs/2507.12547) | People may build a small model on the spot for each new question; do the same with an LLM and a probabilistic language | The closest relative of this project. `synth` is a simple version of it |
| [Domke 2025, Large Language Bayes](https://arxiv.org/abs/2504.14025) (abstract only) | Sample many formal models from the LLM, average them by how well they fit | Repeating `synth` shows how much the answer depends on which model came out |
| [Gandhi et al. 2025, BoxingGym](https://arxiv.org/abs/2501.01540) (abstract only) | Benchmark for agents that experiment and model. Adding an explicit statistical model did not reliably help | A warning: measure whether each part helps. Hence `direct` as a baseline |

**What none of them covers:** they fit models to data, or forecast events that later resolve. Our question is
about one person's unlived life, so there is almost no data and no resolution. That is why this project leans
on Pearl's counterfactual steps (`whatif/engine.py`) and on known-answer claims for testing.
