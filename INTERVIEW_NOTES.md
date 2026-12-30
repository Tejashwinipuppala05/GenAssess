# GenAssess: Research Framing and Implementation Notes

These notes describe the current implementation and provide a defensible starting point for revising a research manuscript. They are not a substitute for the manuscript itself; no conference paper was present in the workspace when these notes were updated.

## 1. Recommended research positioning

Present GenAssess as an **interview-practice prototype that uses a hosted pretrained LLM to generate technical questions and offers opt-in, candidate-specific learning to adapt question selection**. The personal logistic-regression model is fitted from that candidate's opted-in answer history; the hand-written heuristic remains the cold-start strategy. GenAssess does not train a shared model across candidates, fine-tune Gemini, or learn question-generation weights. Current evidence supports a software/prototype description and a small offline benchmark of the former heuristic only; neither question quality nor the personalized model's predictive/adaptive effectiveness has been independently evaluated.

Do not claim that the system improves learning, hiring decisions, candidate fairness, assessment validity, or job performance. Those outcomes have not been tested with participants or validated labels. State novelty narrowly: the project integrates role-specific practice, persisted interview sessions, adaptive question selection, and explainable feedback in one prototype. Whether that integration is novel relative to prior systems must be established through a systematic comparison, not asserted from the implementation alone.

### Draft problem statement

Candidates using a fixed interview-practice sequence may receive questions that do not reflect their stated role, topic, or demonstrated performance. GenAssess combines a pretrained LLM that generates a question, key concepts, and an ideal answer with an opt-in, candidate-specific logistic-regression model that estimates success from that candidate's scored history and helps select the next topic and difficulty. A heuristic remains active until sufficient opted-in data exists. The current offline benchmark evaluates only the earlier heuristic's declared preferences; it does not establish generated-question quality, predictive validity, or improved candidate learning.

### Draft aim and research questions

**Aim:** Specify and evaluate the policy behavior of GenAssess's adaptive technical-question selector against simple baselines, while documenting the evidence needed for a future user study.

- **RQ1:** In a fixed, synthetic answer-history scenario, how often does each selection policy choose a question at the target difficulty and in a role-preferred category?
- **RQ2:** How often does each policy revisit a historically weak topic, and what question-bank diversity trade-off accompanies that behavior?
- **RQ3 (future user study):** Does adaptive practice improve candidate learning, perceived relevance, or calibrated performance compared with a fixed sequence? This is not answered by the current project or benchmark.

## 2. Implemented method (verify against the cited source before submission)

The authenticated technical interview flow is implemented in `src/technical/routes.py`, calls the selector in `src/technical/adaptive.py`, and calls the configured OpenAI-compatible model through `src/question_generator.py`.

1. The session records a target role, experience level, topic, and requested number of questions. Candidate seed questions are restricted to the requested topic when a bank match exists. For the first question, the selector targets Medium difficulty for a fresher and Hard for an experienced candidate.
2. After each answer, the target difficulty moves up one level for a score of at least 80, down one level for a score of at most 40, and otherwise remains at the last question's difficulty. Easy and Hard are the lower and upper bounds.
3. A topic is considered weak when the mean of its scores in the session history is below 60.
4. The current role mapping supplies preferred categories for Data/Analytics and AI/Machine-Learning roles; other roles have no category preference.
5. Before opt-in data is sufficient, each unused seed receives +5 for matching target difficulty, +4 for belonging to a weak topic, and +2 for matching a preferred category, plus a random value in [0, 1). The policy selects randomly from up to the top five. This is the cold-start heuristic.
6. If the candidate opts in for a session, consent is recorded on that session. Only that candidate's answers from opted-in technical sessions are eligible for the personal model; answers from sessions without opt-in are excluded. The model is trained when selecting questions using score >= 60 as the success label, topic-specific intercepts, and a shared difficulty feature. It requires at least eight valid scored examples and both success classes; otherwise the cold-start heuristic remains in use.
7. Once fit, the candidate-specific logistic model estimates success probability for each unused seed. Selection favors a predicted success probability near 0.65, less-practiced topics, and role-preferred categories. This supervised model is individualized, uses only existing candidate answer records, and is not trained across accounts.
8. When the model API key is configured, only the chosen seed's topic and difficulty, target role, and previously delivered prompts are sent to the configured question-generation model. It is asked for a JSON object containing one question, 3-5 key concepts, and an ideal answer. The response is checked for required fields, lengths, concept count, and exact prompt repetition before use. The generated item is tagged with the configured model name and stored as JSON in the SQLite session-question row so reloads, evaluation, and result views use the same question and answer key.
9. If credentials are absent, or provider output/request validation fails, the selected curated question is delivered instead. This fallback and the selection method are shown in the UI; provider errors are logged server-side. Generated question content is not returned with its answer key until evaluation/result time.
10. The topic filter is reapplied to each seed selection when matching bank entries exist; session answers, generated question text, source metadata, and results are persisted in SQLite. Learner answers are not included in the prompt to Gemini.

The LLM is a hosted pretrained model (the current configuration uses Gemini 3.5 Flash-Lite through Google's OpenAI-compatible API); GenAssess does not fine-tune or train it. The personalized component is a simple supervised logistic-regression baseline, not IRT, knowledge tracing, or a validated measure of candidate ability. Its success labels inherit the existing answer evaluator's limitations. Model-generated questions and answer keys may contain errors and have not been independently quality-rated. Answer evaluation uses the configured LLM when available and otherwise a keyword-based fallback. Scores are not validated ground truth; multiple-choice scores are 0/100 while free-text scores are generated by a separate evaluation path.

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

These descriptive values reproduce with seed 2026 and the current bank hash `16c07d4f28553c373633ed2f889393f919638021dddf7687b5c849bd8c02f69c` (1,593 technical-bank entries). They evaluate the former heuristic seed-question selector, not the new candidate-specific model or Gemini-generated question quality. They show that the heuristic follows the configured difficulty and category priorities in this constructed scenario, and selects weak-topic items more often than these two simple baselines. Its lower unique-item count also shows a diversity trade-off. Because the benchmark uses one hand-constructed history, bank metadata, and the same heuristic's criteria as metrics, it is not an independent quality test and does not establish statistical or educational significance.

The benchmark and selector tests above do not assess question-generation quality. Generation, persistence, fallback, and evaluation behavior have separate mocked-provider tests; rerun the focused and full suites before submission, and report environment/version information, exact commit, and generated benchmark JSON with the paper. Do not call the 1,000 draws 1,000 participants or independent real-world cases.

## 4. Evaluation required to support stronger claims

### Offline policy study

- Evaluate multiple pre-registered histories covering role, experience, score, and topic patterns; avoid selecting only a scenario favorable to the heuristic.
- Compare at least: uniform random, fixed sequence, difficulty-only, role-only, and the complete heuristic. Add ablations removing the weak-topic and role terms.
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

The public sources inspected so far do not justify training a GenAssess interview selector:

- **EdNet** is a large educational-interaction dataset, not interview practice. Its authors describe 131,441,538 interactions from 784,309 learners and release it under CC BY-NC 4.0 for research. It may inform related work or a separately scoped knowledge-tracing benchmark, but its outcome labels and learning domain do not validate interview performance. See Lee et al. [1].
- Interview datasets discovered in the initial search were small or synthetic and did not provide independently validated technical-response scores suitable for training an adaptive selector.
- The large ASSISTments Foundational dataset is access-gated and non-commercial with responsible-use requirements; access and license conditions would need approval before any use. It is not interview data.

Accordingly, **do not train or market a learned “proper model” from the current question bank or synthetic labels**. The defensible next step is to keep the selector explicitly labeled as a heuristic while collecting consented, appropriately scored pilot data under an approved protocol. Only then should a model such as an interpretable item-response/knowledge-tracing approach be compared with the current heuristic on held-out users and items. Dataset licenses and suitability must be rechecked before a submission or distribution.

## 6. Related work and contribution boundaries

Related work should be organized around (a) computerized adaptive testing and item-response models, (b) knowledge tracing and sequential learner modeling, (c) adaptive question selection and diversity/fairness, and (d) interview-answer evaluation. Explain that educational knowledge-tracing benchmarks are adjacent methods, not direct evidence for hiring/interview effectiveness. Compare assumptions, input labels, decision objectives, data domain, and evaluation protocol with the proposed work.

The following references are verified starting points, not a complete systematic literature review; check each full paper and the target conference's citation style, and add recent interview-assessment studies that directly match the manuscript:

1. Y. Lee et al., “EdNet: A Large-Scale Hierarchical Dataset in Education,” *AIED 2020*. [arXiv:1912.03072](https://arxiv.org/abs/1912.03072). Dataset license: CC BY-NC 4.0.
2. C. Piech et al., “Deep Knowledge Tracing,” *Advances in Neural Information Processing Systems 28*, 2015. [Proceedings page](https://proceedings.neurips.cc/paper/2015/hash/bac9162b47c56fc8a4d2a519803d51b3-Abstract.html).
3. G. Abdelrahman, Q. Wang, and B. Nunes, “Knowledge Tracing: A Survey,” *ACM Computing Surveys*, 2023. [doi:10.1145/3569576](https://doi.org/10.1145/3569576).
4. S. Shen et al., “A Survey of Knowledge Tracing: Models, Variants, and Applications,” *IEEE Transactions on Learning Technologies*, 2024. [doi:10.1109/TLT.2024.3383325](https://doi.org/10.1109/TLT.2024.3383325).
5. M. Tian et al., “Selective Mixup for Debiasing Question Selection in Computerized Adaptive Testing,” *Proceedings of ACM CIKM 2025*. [doi:10.1145/3746252.3761121](https://doi.org/10.1145/3746252.3761121). Verify final bibliographic details and read the full text before making a technical comparison.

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
