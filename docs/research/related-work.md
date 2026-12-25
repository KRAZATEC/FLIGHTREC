# Related work · 2026-12-24

Targeted review of publication records, abstracts, an institutional report and official
product documentation. Search terms included black-box behavioral fingerprinting,
token-efficient API change detection, TrackLLM and dataset assertions. The blueprint
names topics without complete references. These are verified relevant matches.
No independent replication, systematic coverage or priority claim.

- Linghan Chen, Yudong Gao, Jiyao Wang, Kaiyan Ji and Honglong Chen (2026).
  [Do System Prompts Leave Behavioral Fingerprints? A Large-Scale Empirical Study of Clone Detection via Output Similarity](https://arxiv.org/abs/2608.24461),
  arXiv 2608.24461. Output similarity supports a prompt-clone investigation. A similar
  signature alone cannot establish which application requirement failed. Keep identity
  claims outside FLIGHTREC.
- Timothée Chauvin, Clément Lalanne, Erwan Le Merrer, Jean-Michel Loubes, François Taïani
  and Gilles Tredan (2026). [Token-Efficient Change Detection in LLM APIs](https://arxiv.org/abs/2602.11083),
  arXiv 2602.11083v4. Border inputs can make black-box changes observable with few
  tokens. Their selection objective differs from fixed application probes. Measure
  cost and delay before considering adaptive selection. No transfer of performance estimates.
- Inria and PEReN, contributors (2026). [TrackLLM – How can we tell when a language model’s behaviour has changed?](https://www.sgdsn.gouv.fr/files/files/Publications/TrackLLM.pdf),
  SGDSN report. Public endpoint histories contextualize behavioural shifts. Probability
  access varies by adapter. A historical change alone does not identify affected private
  workflows or prove its cause.
- Promptfoo, [Configuration overview](https://www.promptfoo.dev/docs/configuration/guide/),
  rolling documentation. Test cases and assertions overlap with contract evaluation.
  FLIGHTREC restricts validation to declarative offline checks and excludes executable
  assertions from untrusted suites.
- Langfuse, [Datasets](https://langfuse.com/docs/evaluation/experiments/datasets),
  rolling documentation. Structured inputs and expected outputs support repeatable
  experiments. Evaluate the incremental value of baseline approval, typed impact and
  offline evidence separately. Documentation review cannot establish feature absence.

The [protocol](protocol.md) tests the integration hypothesis with matched ablations.
Review updated sources, peer-review status and commercial feature coverage before
any publication.
