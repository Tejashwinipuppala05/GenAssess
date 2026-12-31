# GenAssess: Research Framing and Implementation Notes

These notes describe the current implementation and provide a defensible starting point for revising a research manuscript. They are not a substitute for the manuscript itself; no conference paper was present in the workspace when these notes were updated.

## 1. Recommended research positioning

Present GenAssess as an **interview-practice prototype that uses a hosted pretrained LLM to generate technical questions and offers opt-in, candidate-specific learning to adapt question selection**. A hierarchical Beta score-estimation model uses fractional score evidence by topic and difficulty; the hand-written heuristic remains the cold-start strategy until five eligible scores exist. GenAssess does not train a shared model across candidates, fine-tune Gemini, or learn question-generation weights. Current evidence includes an offline heuristic-alignment benchmark and a controlled simulation of personalized prediction/selection. Both use synthetic scenarios; neither question quality nor the personalized model's effectiveness has been tested with real candidate data.

Do not claim that the system improves learning, hiring decisions, candidate fairness, assessment validity, or job performance. Those outcomes have not been tested with participants or validated labels. State novelty narrowly: the project integrates role-specific practice, persisted interview sessions, adaptive question selection, and explainable feedback in one prototype. Whether that integration is novel relative to prior systems must be established through a systematic comparison, not asserted from the implementation alone.

### Draft problem statement

Candidates using a fixed interview-practice sequence may receive questions that do not reflect their stated role, topic, or demonstrated performance. GenAssess combines a pretrained LLM that generates a question, key concepts, and an ideal answer with an opt-in, candidate-specific Bayesian model that estimates scores by topic and difficulty from that candidate's history. A heuristic remains active until five eligible opted-in scores exist. A seeded simulation tests the implementation against known synthetic candidate profiles; it does not establish real-world predictive validity, generated-question quality, or improved candidate learning.

### Draft aim and research questions

**Aim:** Specify GenAssess's candidate-specific score estimator and evaluate its prediction and selection behavior in reproducible synthetic simulations; document the evidence needed for a future user study.

- **RQ1:** Under stated synthetic candidate-profile assumptions, how accurately does the hierarchical score estimator predict held-out answers compared with candidate-global and topic-only estimates?
- **RQ2:** In the same simulated profiles, how do personalized selection, the current cold-start heuristic, and random selection compare on expected score, target-score distance, and topic/difficulty coverage?
- **RQ3 (future user study):** Does adaptive practice improve candidate learning, perceived relevance, or calibrated performance compared with a fixed sequence? This is not answered by the current project or benchmark.

## 2. Implemented method (verify against the cited source before submission)

The authenticated technical interview flow is implemented in `src/technical/routes.py`, calls the selector in `src/technical/adaptive.py`, and calls the configured OpenAI-compatible model through `src/question_generator.py`.

1. The session records a target role, experience level, topic, and requested number of questions. Candidate seed questions are restricted to the requested topic when a bank match exists. For the first question, the selector targets Medium difficulty for a fresher and Hard for an experienced candidate.
2. After each answer, the target difficulty moves up one level for a score of at least 80, down one level for a score of at most 40, and otherwise remains at the last question's difficulty. Easy and Hard are the lower and upper bounds.
3. A topic is considered weak when the mean of its scores in the session history is below 60.
4. The current role mapping supplies preferred categories for Data/Analytics and AI/Machine-Learning roles; other roles have no category preference.
5. Before opt-in data is sufficient, each unused seed receives +5 for matching target difficulty, +4 for belonging to a weak topic, and +2 for matching a preferred category, plus a random value in [0, 1). The policy selects randomly from up to the top five. This is the cold-start heuristic.
6. If the candidate opts in for a session, consent is recorded on that session. Only that candidate's free-text answers from opted-in sessions scored by the LLM evaluator are eligible for the personal model; multiple-choice and rule-based scores, and answers from sessions without opt-in, are excluded to avoid mixing scoring methods. The model uses each score as a fractional value between 0 and 1 and groups observations by normalized topic and difficulty. It becomes active after five eligible scores; before that, the cold-start heuristic remains in use.
7. For each topic/difficulty group, the candidate-specific hierarchical Beta score estimator treats each 0-100 score as a fractional success, uses a weak prior for the candidate's overall baseline, and partially pools each cell toward other eligible cells. This is a fractional/pseudo-count model, not an exact Bernoulli posterior. Selection favors an estimated score near 65/100, with a modest posterior-uncertainty bonus to explore poorly observed groups, a less-practiced-topic bonus, and role-preferred categories. This model is individualized, uses only eligible records for the same candidate, and is not trained across accounts.
8. When the model API key is configured, only the chosen seed's topic and difficulty, target role, and previously delivered prompts are sent to the configured question-generation model. It is asked for a JSON object containing one question, 3-5 key concepts, and an ideal answer. The response is checked for required fields, lengths, concept count, and exact prompt repetition before use. The generated item is tagged with the configured model name and stored as JSON in the SQLite session-question row so reloads, evaluation, and result views use the same question and answer key.
9. If credentials are absent, or provider output/request validation fails, the selected curated question is delivered instead. This fallback and the selection method are shown in the UI; provider errors are logged server-side. Generated question content is not returned with its answer key until evaluation/result time.
10. The topic filter is reapplied to each seed selection when matching bank entries exist; session answers, generated question text, source metadata, and results are persisted in SQLite. Learner answers are not included in the prompt to Gemini.

The LLM is a hosted pretrained model accessed through the configured OpenAI-compatible provider; GenAssess does not fine-tune or train it. Record the exact model identifier, endpoint, prompt, parameters, and date for any study because environment configuration can vary. The personalized component is a small hierarchical Bayesian score-estimation baseline, not IRT, knowledge tracing, or a validated measure of candidate ability. It treats fractional bounded scores as pseudo-count evidence; this modeling approximation must be described accurately. Its score evidence inherits the existing answer evaluator's limitations. Model-generated questions and answer keys may contain errors and have not been independently quality-rated. Answer evaluation now uses an explicit four-band technical rubric and temperature 0 when a provider is configured, validates the response fields, and logs provider/parse failures before using the keyword-based fallback. Hosted model output is not guaranteed deterministic even at temperature 0. Scores are not validated ground truth; multiple-choice scores are 0/100 while free-text scores are generated by a separate evaluation path.

The separate legacy domain prototype in `src/interview.py` uses different difficulty thresholds (at least 75 to move up and below 45 to move down) and in-memory state. Do not combine its method with the authenticated technical selector when describing the implemented system.

## 3. Reproducible result currently available

Run from the repository root:

```powershell
.\.venv\Scripts\python.exe -m scripts.evaluate_technical_selector --trials 1000 --seed 2026
.\.venv\Scripts\python.exe -m pytest tests\test_technical_adaptive.py tests\test_question_banks.py -q
```

The seeded benchmark uses a **single synthetic history** (a low score on one topic and a high score on another) and makes 1,000 seeded one-step recommendations per strategy. It evaluates alignment with the policy's own preferences, not real candidate outcomes.

| Strategy | Target-difficulty match | Weak-topic selection | Preferred-role category | Unique questions / 1,000 |
|---|---:|---:|---:|---:|
| Adaptive heuristic | 100.0% | 20.5% | 100.0% | 137 |
| Uniform random | 35.2% | 2.0% | 23.9% | 742 |
| Target-difficulty-only | 100.0% | 0.1% | 21.1% | 484 |

These descriptive values reproduce with seed 2026 and the current bank hash `16c07d4f28553c373633ed2f889393f919638021dddf7687b5c849bd8c02f69c` (1,593 technical-bank entries). They evaluate the cold-start heuristic seed-question selector, not Gemini-generated question quality. They show alignment with configured difficulty and category priorities in one constructed scenario. The diversity result illustrates a trade-off. Because the benchmark uses one hand-constructed history, bank metadata, and the heuristic's own criteria as metrics, it is not an independent quality test and establishes no statistical or educational significance.

The benchmark and selector tests above do not assess question-generation quality. Generation, persistence, fallback, and evaluation behavior have separate mocked-provider tests; rerun the focused and full suites before submission, and report environment/version information, exact commit, and generated benchmark JSON with the paper. Do not call the 1,000 draws 1,000 participants or independent real-world cases.

### Personalized-selector simulation

Reproduce the controlled simulation with:

```powershell
.\.venv\Scripts\python.exe -m scripts.evaluate_personalized_selector --candidates 200 --episodes 30 --seed 2026 --json-out reports\personalized-selector-simulation.json
```

Each synthetic candidate has a latent ability drawn uniformly from [0.42, 0.78], topic effects, scenario-dependent difficulty offsets, and Normal(0, 18) score noise clipped to [0, 100]. Five randomly sampled warm-up scores train the candidate model. Prediction is evaluated against five held-out synthetic scores in each of 12 topic/difficulty cells. Selection runs for 30 questions per policy, without repeating a question ID. The nine policies are personalized, cold-start heuristic, uniform random, balanced round-robin fixed curriculum, bank-order fixed sequence, difficulty-only, role-only, and two cold-start heuristic ablations. The bank-order sequence is retained as a diagnostic; the balanced curriculum is the fixed-practice comparator because it visits all 12 cells. The same candidate/question score is shared when multiple policies select that item, reducing response-noise variance in paired comparisons. The report includes candidate-level percentile-bootstrap intervals and paired candidate differences.

With seed 2026 and 200 simulated candidates, held-out RMSE was **23.24** [candidate-bootstrap 95% CI 22.73, 23.78] for the hierarchical estimator, **23.38** [22.91, 23.87] for the topic-mean baseline, **23.95** [23.47, 24.45] for the candidate-global baseline, and **25.91** [25.23, 26.63] for the fixed 65-point prior. The paired candidate-level MSE difference versus the topic baseline was -6.86 [-12.80, -0.52]. In the matched-additive scenario, mean expected scores were 63.74 (personalized), 55.17 (heuristic), 58.00 (uniform), 58.00 (balanced fixed curriculum), and 70.34 (bank-order fixed). The bank-order sequence's score came with only 8.3% topic/difficulty coverage; the balanced sequence covered all 12 cells and uniform selection covered 93.9%. Personalized target distance was 8.44 points and coverage was 57.5%. The personalized-minus-heuristic paired expected-score difference was 8.57 points [7.53, 9.68].

The five-scenario sensitivity suite includes topic-dominant, difficulty-dominant, inverted-difficulty, and homogeneous conditions in addition to matched-additive. The estimator's RMSE was worse than topic-shrunk mean in the topic-dominant and homogeneous conditions, demonstrating that its small matched-scenario gain is not robust across all selected assumptions. Full reports are `reports/personalized-selector-simulation.json` and `reports/personalized-selector-sensitivity.json`.

These are simulation outputs, not participant results. The assumed latent model shares topic and difficulty effects that resemble the estimator's structure; this creates a risk of favorable simulation assumptions. Results establish only that the implementation behaves as expected under this specified synthetic generator. They do not establish that the answer evaluator produces calibrated labels, that the model works on actual candidate histories, or that candidates learn more. The simulation does not assess generated question quality, hiring validity, or fairness. Treat its confidence intervals as Monte Carlo uncertainty conditional on this simulation, not external-validity intervals.

## 4. Evaluation required to support stronger claims

### Offline policy study

- Evaluate multiple pre-registered histories covering role, experience, score, and topic patterns; avoid selecting only a scenario favorable to the heuristic.
- The current synthetic comparison includes uniform random, fixed sequence, difficulty-only, role-only, full heuristic, two heuristic ablations, and personalized selection. Still assess these policies using candidate-informed, preregistered scenarios and independently justified data-generating assumptions.
- Report question-bank coverage, target-difficulty/category/weak-topic rates, repetition/diversity, and run-to-run uncertainty across seeds and scenarios.
- Include all weights, thresholds, tie-breaking behavior, random seeds, question-bank version/hash, and scenario-generation rules.
- Use an independently defined relevance rubric, assessed by multiple subject-matter experts with inter-rater agreement, if making question-quality claims.

### Prospective user study

- Define inclusion criteria, recruitment, consent, sample-size rationale, tasks, duration, and a pre-specified analysis plan.
- Compare adaptive and non-adaptive practice with randomized assignment or counterbalanced crossover; prevent question leakage between conditions.
- Use a validated, blinded scoring rubric and report inter-rater reliability. Separate multiple-choice correctness, free-text rubric scores, and LLM-generated feedback.
- Measure learning with a held-out pre/post assessment, not only the score generated by the system being evaluated. Treat perceived relevance and usability as separate outcomes.
- Check subgroup performance and differential exposure before claiming fairness. Obtain required institutional/ethics approval and protect participant data.

No human-subject evaluation, validated scoring set, inter-rater study, or fairness analysis is included in the current repository. Add results only after those studies are actually run.

## 5. Public-data and model decision

The public sources inspected so far do not justify training a shared GenAssess interview selector:

- **EdNet** is a large educational-interaction dataset, not interview practice. Its authors describe 131,441,538 interactions from 784,309 learners and release it under CC BY-NC 4.0 for research. It may inform related work or a separately scoped knowledge-tracing benchmark, but its outcome labels and learning domain do not validate interview performance. See Lee et al. [1].
- Interview datasets discovered in the initial search were small or synthetic and did not provide independently validated technical-response scores suitable for training an adaptive selector.
- The large ASSISTments Foundational dataset is access-gated and non-commercial with responsible-use requirements; access and license conditions would need approval before any use. It is not interview data.

Accordingly, **do not train or market a shared learned model from the current question bank or synthetic labels**. The code includes an opt-in per-candidate Bayesian score-estimation baseline, but the repository currently has no eligible opt-in examples and no evaluation on real candidate data. The controlled simulation is implementation evidence only and uses assumptions aligned with the estimator. Collect consented, consistently scored pilot data under an approved protocol before claiming it improves adaptation. A future shared model such as an interpretable item-response/knowledge-tracing approach would need appropriate data permissions and evaluation on held-out users and items. Dataset licenses and suitability must be rechecked before a submission or distribution.

## 6. Related work and contribution boundaries

Related work should be organized around (a) computerized adaptive testing and item-response models, (b) knowledge tracing and sequential learner modeling, (c) adaptive question selection and diversity/fairness, and (d) interview-answer evaluation. Explain that educational knowledge-tracing benchmarks are adjacent methods, not direct evidence for hiring/interview effectiveness. Compare assumptions, input labels, decision objectives, data domain, and evaluation protocol with the proposed work.

The following references are verified starting points, not a complete systematic literature review; check each full paper and the target conference's citation style, and add recent interview-assessment studies that directly match the manuscript:

1. Y. Lee et al., “EdNet: A Large-Scale Hierarchical Dataset in Education,” *AIED 2020*. [arXiv:1912.03072](https://arxiv.org/abs/1912.03072). Dataset license: CC BY-NC 4.0.
2. C. Piech et al., “Deep Knowledge Tracing,” *Advances in Neural Information Processing Systems 28*, 2015. [Proceedings page](https://proceedings.neurips.cc/paper/2015/hash/bac9162b47c56fc8a4d2a519803d51b3-Abstract.html).
3. G. Abdelrahman, Q. Wang, and B. Nunes, “Knowledge Tracing: A Survey,” *ACM Computing Surveys*, 2023. [doi:10.1145/3569576](https://doi.org/10.1145/3569576).
4. S. Shen et al., “A Survey of Knowledge Tracing: Models, Variants, and Applications,” *IEEE Transactions on Learning Technologies*, 2024. [doi:10.1109/TLT.2024.3383325](https://doi.org/10.1109/TLT.2024.3383325).
5. R. Oliveira et al., “Automatic Question Generation with Large Language Models: A Survey,” *ACM Computing Surveys*, vol. 58, no. 15, pp. 1–34, 2026. [doi:10.1145/3832773](https://doi.org/10.1145/3832773). Crossref metadata describes a PRISMA review of 132 educational AQG studies published 2023–2025; read the review and assess its search coverage before using it as a systematic-review precedent.
6. J. Ling and M. Afzaal, “Automatic question-answer pairs generation using pre-trained large language models in higher education,” *Computers and Education: Artificial Intelligence*, vol. 6, 2024. [doi:10.1016/j.caeai.2024.100252](https://doi.org/10.1016/j.caeai.2024.100252).
7. N. Ahmed, Z. Iqbal, R. Khan, F. N. Al-Aswadi, G. S. AlDharhani, and H. Y. Chan, “Automated question generation from job descriptions using large language models: an evaluation of role-fit and fairness,” *IET Conference Proceedings*, vol. 2025, no. 3, pp. 628–635, 2025. [doi:10.1049/icp.2025.1174](https://doi.org/10.1049/icp.2025.1174). Review the full paper before making detailed comparisons.

These are starting points, not a systematic literature review. The references on educational knowledge tracing are adjacent method literature, not direct evidence for interview practice. The 2025 job-description paper is closer to GenAssess's generation context, but no reproduction or direct method comparison has been completed.

Do not describe the heuristic as state of the art. The state-of-the-art discussion must compare the exact target task and evidence, not just mention that a model exists.

## 7. Recommended manuscript structure

1. Abstract with the specific research question, method, dataset/scenario, measured results, and limitations.
2. Introduction: practical problem, evidence-backed gap, research questions, and modest contributions.
3. Related work: adaptive testing, knowledge tracing, interview practice/evaluation; make the domain mismatch explicit.
4. System and method: architecture, bank construction, selector formula, score definitions, model/API configuration, fallbacks, and persistence.
5. Experimental protocol: baselines, data provenance, scenario generation, metrics, seeds, and reproducibility.
6. Results: report observed values without causal language; include uncertainty only where computed appropriately.
7. Discussion: explain observed alignment/diversity trade-offs and what they do not imply.
8. Limitations, ethics, and threats to validity.
9. Conclusion and future prospective evaluation.

## 8. Reviewer-response guardrails

- **Novelty:** Reframe as a transparent prototype and integration; do not claim a new trained model or proven novel algorithm.
- **Problem/objectives:** Use the bounded problem statement and RQs above.
- **Method detail:** Include the weights, thresholds, score sources, bank hash, and exact session flow.
- **Experiments/comparison:** Present the offline benchmark only as policy-alignment evidence; add user-study evidence before effectiveness claims.
- **State of the art/references:** Expand the literature review and make direct, verified comparisons; the list above is an initial bibliography.
- **Results/discussion:** Explain the diversity cost and synthetic-scenario limitation.
- **Organization/presentation:** Follow the section order above and keep claims synchronized with measured results.

The actual conference manuscript was not found in the repository. Apply this framing to the paper itself once its source file is provided; these project notes alone do not constitute a revised submission.
