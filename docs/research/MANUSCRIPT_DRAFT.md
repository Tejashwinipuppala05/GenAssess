# GenAssess: A Research-Transparent Prototype for Adaptive Technical Interview Practice

> **Working manuscript draft — not conference-ready.** This draft documents the implementation and synthetic experiments currently in the repository. It does not report a human-subject study, validate candidate scores, establish fairness, or demonstrate improved learning or hiring outcomes. Related work must be checked against full texts and the target venue before submission.

## Abstract

Technical interview-practice systems can combine generated prompts with candidate-specific question selection, but an integrated prototype does not by itself establish assessment validity or learning benefit. We describe GenAssess, a web-based technical interview-practice prototype that generates role- and topic-conditioned questions with a hosted pretrained language model and optionally selects later questions using a candidate-specific score estimator. The estimator consumes only opted-in free-text answers whose evaluator method is recorded as LLM evaluation; it does not train a shared model or fine-tune the question generator. We specify the selector and report a seeded simulation comparing score prediction and question-selection policies under synthetic candidate profiles. In the matched additive scenario, the estimator's held-out score RMSE was 23.24 points (candidate-bootstrap 95% interval 22.73–23.78), compared with 23.38 for a topic-shrunk mean baseline and 23.95 for a candidate-global baseline. The small simulated difference from the topic baseline is conditional on an assumed generator that shares structure with the estimator. These results establish implementation behavior under simulated assumptions only; they do not establish effectiveness on real candidates. We identify a preregistered, ethics-approved validation study and independent question review as necessary next steps.

**Keywords:** adaptive practice; question generation; technical interviews; learner modeling; large language models; simulation

## 1. Introduction

Technical interview practice is often presented as a fixed sequence even when candidates request different roles or topics and demonstrate different performance across topics. GenAssess explores a bounded software question: can a practice prototype combine model-generated technical questions with a transparent, opt-in, candidate-local selector, and what does a controlled simulation reveal about its behavior?

This is not a study of hiring decisions, employment screening, candidate ability, or learning gains. The current score source is an application evaluator, not an independently validated criterion. In addition, hosted LLM question generation can produce incorrect or poorly scoped questions; generated questions have not yet been rated by independent subject-matter experts.

### 1.1 Problem and aim

**Problem statement.** A technical interview-practice prototype needs to select questions that reflect a candidate's requested practice context and, where the candidate opts in, their own prior practice scores, while avoiding unsupported claims that an application-generated score is a valid measure of ability.

**Aim.** Specify the implementation and evaluate its score-prediction and question-selection behavior under reproducible, explicitly synthetic candidate profiles.

### 1.2 Research questions and hypotheses

- **RQ1:** Under the specified synthetic score-generating assumptions, how does the candidate-local estimator's held-out score-prediction error compare with fixed-prior, candidate-global, and topic-shrunk baselines?
- **RQ2:** Under those same assumptions, how do personalized selection, cold-start and ablated heuristics, random selection, and a balanced fixed curriculum differ in expected synthetic score, distance from a 65-point target, and topic/difficulty coverage?
- **RQ3 (future; unanswered):** In a prospectively registered and ethics-approved study, does adaptive practice improve held-out assessment performance or perceived relevance relative to a fixed practice sequence?

The simulation is descriptive and exploratory. RQ1/RQ2 are conditional on the generator and do not test a human-population hypothesis. RQ3 requires a separate study and is not addressed here.

### 1.3 Contribution and novelty boundary

The contribution claimed here is an implementation artifact and a reproducible simulation protocol: (1) a persisted role/topic-conditioned technical practice flow with an opt-in candidate-local selector; (2) explicit isolation of eligible score records and transparent cold-start behavior; and (3) a documented synthetic comparison with named prediction baselines and limitations. We do **not** claim a new Bayesian method, a new foundation model, a validated interview instrument, or a demonstrated improvement in candidate outcomes. Whether the integration is novel requires a systematic comparison with deployed and published interview-preparation systems; this draft does not establish priority or originality.

The static behavioral-question bank in `src/question_banks/behavioral.py` is outside the evaluated adaptive method. It contains original prompts marked Medium, shared generic follow-up dimensions, and common evaluation criteria; it has not been psychometrically validated. This paper's scope is the persisted technical-interview flow only, not intelligent recruitment or recruiter decision support.

## 2. Related work

Adaptive educational systems include knowledge-tracing models that estimate learner knowledge over sequences of item responses [1–3]. These methods provide relevant modeling context, but their educational labels, item assumptions, and outcomes are not direct evidence for technical-interview performance. In particular, GenAssess's score estimator is not deep knowledge tracing, item-response theory, or an ability-scale model.

Automatic question generation has also been studied in educational settings. Oliveira et al. review 132 studies on LLM-based educational question generation published between 2023 and 2025, including question types, difficulty control, and evaluation strategies [4]. Ling and Afzaal examine pretrained LLM generation of question-answer pairs in higher education [5]. The title and bibliographic record of Ahmed et al. identify job-description-conditioned LLM question generation and role-fit/fairness as their topic [6]; detailed methodological or outcome claims require full-text review. These works motivate evaluating generated-question correctness, role relevance, and fairness independently. GenAssess has not reproduced or directly compared against their systems; no head-to-head claim is made.

LLM-based evaluators are also an adjacent methodological concern. Liu et al.'s G-Eval evaluates generated summaries and dialogue with an LLM-based rubric/form-filling approach; the ACL Anthology abstract reports that LLM evaluators still have limitations in correspondence with human judgment and may favor LLM-generated text [7]. This motivates independent validation of GenAssess's answer scores, but G-Eval does not validate technical-answer scoring or candidate assessment. The exact research gap remains unestablished: the bounded search documented in [RELATED_WORK_REVIEW.md](./RELATED_WORK_REVIEW.md) is a rapid scoping review, not an exhaustive systematic review. It should be extended and preregistered or fully specified before a paper claims novelty.

| Work | Evidence/domain | Relationship to GenAssess | Comparison not yet established |
|---|---|---|---|
| Piech et al. [1] | Sequential knowledge tracing in education | Foundational sequential learner-modeling context | Different model, educational response labels, and objective; no direct benchmark |
| Abdelrahman et al. [2]; Shen et al. [3] | Surveys of knowledge-tracing models | Taxonomy and adjacent learner-modeling methods | Surveys do not validate this application's candidate scores or selector |
| Oliveira et al. [4] | Survey of 132 LLM-based educational question-generation studies published 2023–2025 | Recent taxonomy of generation tasks, difficulty control, and evaluation | Education-focused; full survey should inform a systematic review, not serve as a direct system baseline |
| Ling and Afzaal [5] | LLM-generated QA pairs in higher education | Adjacent LLM question-generation use | Educational rather than technical-interview domain; no reproduction or direct comparison |
| Ahmed et al. [6] | LLM question generation from job descriptions; role-fit/fairness in the title and proceedings record | Closest currently identified job-related question-generation work | Full paper and evaluation details must be reviewed; not reproduced or compared head-to-head |
| Liu et al. [7] | LLM-based evaluation of generated summaries and dialogue | Supports the need to validate model-generated evaluation against human ratings | Different task; does not establish reliability or validity for technical interview answer scoring |

This table is a scope aid, not a claim that the listed works exhaust the state of the art.

## 3. System and method

### 3.1 Application flow and question generation

In the authenticated technical-practice route, a candidate supplies target role, experience level, topic, and session question count. The selector chooses a curated seed item. If the configured provider is available, the generation request receives the role, selected topic and difficulty, and previously delivered prompts; the candidate's written answer is not passed to the generator. The configured hosted model is prompted for a question, key concepts, and ideal answer. Structural and repetition checks run before the output is used. When provider credentials are absent or generation fails validation, the curated seed is used. The chosen question, generation metadata, and answer key are stored with the session for reload and evaluation.

This provider-backed generator is not trained on candidate data. The implementation defaults to an OpenAI-compatible API, with `OPENAI_MODEL` defaulting to `gpt-4o-mini`; environment configuration may change the endpoint and model. The exact provider, model revision, endpoint, installed package versions, prompt snapshot, and provider data-retention terms for a study deployment are not established by the current simulation and must be recorded using the deployment record before any study.

### 3.2 Score eligibility and consent boundary

The candidate-local model uses only records whose technical session has `personalized_learning = 1` and whose answer method is exactly `LLM evaluation`. Multiple-choice and rule-fallback scores are excluded from this learner history. This personalization opt-in is a product feature and is **not** research consent. Research participation has a separate, disabled-by-default versioned consent flag and expert review queue. Research collection must remain disabled until written institutional approval and finalized study materials and processing disclosures are in place.

The free-text evaluator sends the question, expected concepts, reference answer, and candidate answer as JSON to the configured OpenAI-compatible provider at temperature 0. Its prompt instructs the model to evaluate technical content only, treat candidate text as untrusted data, accept equivalent phrasing, and use four broad score bands (0–39, 40–59, 60–79, 80–100). The API validates the response's score type/range and feedback fields; malformed output or provider errors produce a logged rule-based fallback with a different method label. Temperature 0 does not guarantee deterministic output from a hosted provider. This rubric and evaluator remain unvalidated; no independent rater study has established score reliability or validity.

Because there is no independently scored response dataset, score-prediction results must not be interpreted as accuracy at measuring competence.

### 3.3 Candidate-local fractional-score estimator

For eligible example \(i\), let \(y_i=s_i/100\), where \(s_i\in[0,100]\); let \(t_i\) be the normalized topic and \(d_i\) the normalized difficulty. The model activates after at least five valid eligible examples for that candidate. It treats each bounded score as fractional evidence. This is a pseudo-count approximation; it is not an exact Bernoulli likelihood for continuous rubric scores.

For a queried topic-difficulty cell \(c=(t,d)\), remove observations in that cell when constructing the pooled prior. Let \(N_{-c}\) and \(S_{-c}\) be the number and sum of fractional scores outside the cell. With fixed base prior \((\alpha_0,\beta_0)=(2.6,1.4)\), define:

\[
g_c=\frac{\alpha_0+S_{-c}}{\alpha_0+\beta_0+N_{-c}}.
\]

For topic and difficulty marginals excluding the queried cell, let \(n_{t,-c},s_{t,-c},n_{d,-c},s_{d,-c}\) be their counts and fractional-score sums. With fixed pooling strength \(k=4\):

\[
m_t=\frac{k g_c+s_{t,-c}}{k+n_{t,-c}},\qquad
m_d=\frac{k g_c+s_{d,-c}}{k+n_{d,-c}},\qquad
\mu_c=\operatorname{clip}(m_t+m_d-g_c,0.05,0.95).
\]

For cell count \(n_c\) and fractional-score sum \(s_c\), the pseudo-posterior parameters are:

\[
\alpha_c=k\mu_c+s_c,\qquad
\beta_c=k(1-\mu_c)+n_c-s_c.
\]

The prediction is \(\hat p_c=\alpha_c/(\alpha_c+\beta_c)\). The implementation's exploration proxy is the Beta variance square root \(\sqrt{\alpha_c\beta_c/[(\alpha_c+\beta_c)^2(\alpha_c+\beta_c+1)]}\). Since the evidence is fractional and the model is not a calibrated generative model, this quantity is a model-based ranking heuristic, **not validated posterior uncertainty**.

### 3.4 Selection and cold-start

With an active personalized model, a candidate question \(q\) receives:

\[
U(q)=1-|\hat p_q-0.65|+0.2\,u_q+\frac{0.1}{\sqrt{1+n_{t(q)}}}
+0.05\,I[\text{category}(q)\text{ is preferred for the role}],
\]

where \(u_q\) is the exploration proxy and \(n_{t(q)}\) is the candidate's eligible-history count for that topic. The implementation chooses randomly among items within 0.01 of the maximum utility. The 0.65 target and coefficients are hand-set constants, not fit or tuned on validation data. No claim is made that 65 is an optimal challenge point.

Before five eligible examples, the cold-start heuristic assigns target difficulty Medium for a fresher and Hard for an experienced candidate on the first item. Thereafter it moves one level harder after a score of at least 80, one level easier after a score of at most 40, and otherwise retains the preceding difficulty; Easy and Hard are bounds. A topic is weak when its within-session mean is below 60. The selector adds 5 points for a target-difficulty match, 4 for a weak topic, 2 for a preferred role category, and a seeded/unseeded random tie-break in [0,1). It selects uniformly among the five highest-ranked unused items (or fewer when fewer remain). Data/Analytics roles prefer SQL, DBMS, DSA, Software Engineering, and Cloud; AI/Machine-Learning roles prefer DSA, Software Engineering, and Cloud. Other roles have no category bonus. This is a hand-designed policy, not state of the art.

## 4. Experimental method

### 4.1 Synthetic data-generating process

The checked-in simulation creates synthetic candidate ability, topic effects, and topic/difficulty expected scores. It generates five warm-up examples per simulated candidate, predicts five held-out synthetic scores in each of 12 cells, and runs 30-question policy episodes. The original matched-additive condition uses candidate ability Uniform(0.42, 0.78), topic effects Normal(0, 0.13), difficulty offsets (+12, 0, -13 score points for Easy, Medium, Hard), clipping to [12, 92], and independent Normal(0, 18) score noise clipped to [0,100]. The seed, scenario, profile count, and report are recorded in the machine-readable output.

Prediction baselines are (a) a fixed 65-point prior, (b) a candidate-global mean with prior mean 65 and strength 4, (c) a topic mean shrunk toward the candidate-global mean with strength 4, and (d) the implemented estimator. Selection policies are the personalized selector; the production cold-start heuristic; uniform random; a balanced, round-robin fixed curriculum across topic/difficulty cells; the bank-order fixed sequence; difficulty-only and role-category-only heuristics; and ablations of the cold-start heuristic without its weak-topic or role-category term. All strategies are evaluated against the same candidate-specific, per-question synthetic scores, so a question's simulated response is shared when multiple policies select it. This common-random-number design reduces noise from response generation in paired comparisons. Reported intervals resample candidate-level metrics; they quantify simulation variability conditional on the generator and are not population confidence intervals.

### 4.2 Sensitivity analysis

The sensitivity suite evaluates five declared generators: matched additive, topic-dominant, difficulty-dominant, inverted difficulty, and homogeneous (no topic or difficulty differences). The matched condition deliberately exposes estimator-generator alignment; inverted and homogeneous conditions probe misspecification and no-signal behavior. Suite outputs are exploratory robustness checks, not a substitute for real candidate data or independent validation.

### 4.3 Metrics and reproducibility

Prediction uses held-out root mean squared error (points). Selection reports expected and observed synthetic score, absolute distance to a fixed 65-point target, and fraction of the 12 topic-difficulty cells visited. Paired differences are calculated at the candidate level for every policy baseline and metric. The target-distance metric describes target matching, not learning or difficulty calibration. Topic/difficulty coverage trades off against repeated practice and should not be treated as an outcome benefit. The JSON report records deterministic seeds, Python/platform information, and SHA-256 checksums of the simulation and selector source files. A submission artifact should additionally archive the exact repository revision, dependency lock/environment, generated JSON, and full test command.

## 5. Results

In the matched-additive run (200 simulated candidates, 30 questions per policy, seed 2026), held-out RMSE was 23.24 (candidate-bootstrap interval 22.73–23.78) for the candidate-local estimator, 23.38 (22.91–23.87) for the topic-shrunk baseline, 23.95 (23.47–24.45) for candidate-global, and 25.91 (25.23–26.63) for the fixed prior. The personalized-minus-topic baseline paired MSE difference was -6.86 (interval -12.80 to -0.52).

Mean expected synthetic scores were 63.74 for personalized selection, 55.17 for the cold-start heuristic, 58.00 for uniform random, 58.00 for the balanced fixed curriculum, and 70.34 for the bank-order fixed sequence. The difficulty-only, role-category-only, no-weak-topic, and no-role-category policies scored 58.34, 58.09, 58.32, and 55.32, respectively. Their topic/difficulty coverage values were 57.5%, 35.7%, 93.9%, 100.0%, 8.3%, 77.4%, 73.1%, 59.7%, and 37.4% in that same order. Personalized selection's paired expected-score difference versus the heuristic was 8.57 points (candidate-bootstrap interval 7.53–9.68). Versus the balanced fixed curriculum, the paired expected-score difference was 5.75 points (4.46–7.04), the target-distance difference was -7.68 points (-8.34 to -7.03), and the topic/difficulty-coverage difference was -42.5 percentage points (-45.0 to -39.9). These are simulated comparisons only.

The bank-order fixed sequence has a high expected score in this scenario while revisiting only 8.3% of cells, because item order is coupled to the synthetic generator's topic/difficulty ordering. We therefore include a balanced fixed curriculum that rotates over all 12 cells, which is the more appropriate fixed-practice comparator. Personalized selection scored higher than that balanced curriculum in this generator but covered substantially fewer cells and targeted the chosen 65-point region. This remains a simulator result, not a learning gain. The comparison illustrates that score, target matching, and breadth are distinct objectives; neither expected simulated score nor target distance is a validated learning outcome. Results reproduce from `reports/personalized-selector-simulation.json`. The synthetic generator is author-selected and shares additive topic/difficulty structure with the estimator, so favorable assumptions remain possible. Uniform random has high coverage, illustrating a coverage-versus-concentration trade-off.

The sensitivity suite (200 candidates per scenario, 30 questions per policy, seeds 2026–2030) shows that the prediction result is not uniform across assumptions:

| Synthetic scenario | Estimator RMSE | Topic-shrunk RMSE | Personalized target-distance mean |
|---|---:|---:|---:|
| Matched additive | 23.24 | 23.38 | 8.44 |
| Topic dominant | 24.02 | 23.17 | 11.80 |
| Difficulty dominant | 23.11 | 24.50 | 8.59 |
| Inverted difficulty | 22.10 | 22.29 | 8.71 |
| Homogeneous | 18.75 | 18.72 | 9.48 |

In the topic-dominant and homogeneous conditions, the estimator does not beat the topic-shrunk baseline on RMSE. Across these synthetic generators, personalized selection is closer on average to its fixed 65-point target than the random policy, but this target is hand-chosen, not a validated learning objective. The heuristic performs particularly poorly in the topic-dominant and inverted-difficulty cases, illustrating sensitivity to its fixed experience-to-difficulty mapping. Full outputs and intervals are in `reports/personalized-selector-sensitivity.json`.

**Do not use any of these results as real-candidate evidence.** The scenario suite probes selected assumptions but is not exhaustive, independently specified, or calibrated from participant data.

## 6. Discussion

The matched simulation suggests that the implementation can rank questions toward the chosen 65-point target when its estimated topic/difficulty structure resembles the synthetic response generator. Its small RMSE advantage over the topic-shrunk baseline is not evidence that the estimator better predicts real responses. The personalized policy's lower coverage than random selection is consistent with concentrating on a target region rather than maximizing breadth. Whether that trade-off benefits practice requires a prespecified pedagogical objective and a participant study with an external outcome measure.

The score target, pooling constants, eligibility threshold, and utility weights were not estimated from independent data. The system's question generator and free-text evaluator both involve hosted LLM behavior; generated questions, answer keys, and scores can be wrong or change with provider configuration. A proper experiment therefore needs blinded independent question ratings and an independently defined assessment outcome, ideally rated under a prespecified rubric by multiple assessors.

## 7. Limitations and threats to validity

1. **Construct validity:** Application-generated scores are not ground-truth ability or learning measures.
2. **Internal validity:** The simulation is authored, synthetic, and partly structurally aligned with the candidate model. It does not rule out advantages for other data-generating processes.
3. **External validity:** No real candidates, experts, workplaces, or hiring decisions were studied.
4. **Question validity:** Technical prompts and answer keys have not been independently reviewed; generated-content quality is unknown.
5. **Model specification:** Fractional scores are used as pseudo-count evidence in a Beta-shaped calculation. The resulting uncertainty proxy is not calibrated.
6. **Fairness:** No subgroup analysis, differential item functioning, or exposure audit was conducted.
7. **Reproducibility:** Provider behavior can drift; final submissions must pin provider, model identifier, prompt, parameters, package versions, and exact code revision.
8. **Scope:** The behavioral bank and recruiter-facing features are not part of this evaluation; no intelligent-recruitment claim is substantiated.
9. **Ethics and privacy:** Research consent, retention, withdrawal deadlines, provider processing terms, and institutional approval remain to be finalized. Research collection is disabled by default.

## 8. Conclusion and next study

GenAssess is an implementation prototype with a candidate-local adaptation option, not a validated interview assessment or recruitment model. Current evidence is limited to software tests and synthetic simulation. The next credible research step is an institutionally approved pilot with an independently reviewed question set, a prespecified comparator and analysis, blinded outcome scoring, participant-level validation, subgroup safeguards, and full disclosure of external model processing. Until then, claims should remain limited to system behavior and simulation results.

## References (initial; not a systematic review)

1. C. Piech et al., “Deep Knowledge Tracing,” *Advances in Neural Information Processing Systems*, vol. 28, 2015. [Proceedings](https://proceedings.neurips.cc/paper/2015/hash/bac9162b47c56fc8a4d2a519803d51b3-Abstract.html).
2. G. Abdelrahman, Q. Wang, and B. Nunes, “Knowledge Tracing: A Survey,” *ACM Computing Surveys*, 2023. [doi:10.1145/3569576](https://doi.org/10.1145/3569576).
3. S. Shen et al., “A Survey of Knowledge Tracing: Models, Variants, and Applications,” *IEEE Transactions on Learning Technologies*, vol. 17, pp. 1858–1879, 2024. [doi:10.1109/TLT.2024.3383325](https://doi.org/10.1109/TLT.2024.3383325).
4. R. Oliveira et al., “Automatic Question Generation with Large Language Models: A Survey,” *ACM Computing Surveys*, vol. 58, no. 15, pp. 1–34, 2026. [doi:10.1145/3832773](https://doi.org/10.1145/3832773).
5. J. Ling and M. Afzaal, “Automatic question-answer pairs generation using pre-trained large language models in higher education,” *Computers and Education: Artificial Intelligence*, vol. 6, 2024. [doi:10.1016/j.caeai.2024.100252](https://doi.org/10.1016/j.caeai.2024.100252).
6. N. Ahmed et al., “Automated question generation from job descriptions using large language models: an evaluation of role-fit and fairness,” *IET Conference Proceedings*, vol. 2025, no. 3, pp. 628–635, 2025. [doi:10.1049/icp.2025.1174](https://doi.org/10.1049/icp.2025.1174).
7. Y. Liu, D. Iter, Y. Xu, S. Wang, R. Xu, and C. Zhu, “G-Eval: NLG Evaluation using GPT-4 with Better Human Alignment,” in *Proceedings of the 2023 Conference on Empirical Methods in Natural Language Processing*, pp. 2511–2522, 2023. [doi:10.18653/v1/2023.emnlp-main.153](https://doi.org/10.18653/v1/2023.emnlp-main.153).

Before submission, verify every reference against the final publisher record and read the complete papers; add direct work on interview practice, technical-response scoring, and adaptive test item selection. Do not rely on citation metadata alone for claims about another paper's findings.

## Reviewer-comment crosswalk

| Reviewer point | Current status | Improvement made | Remaining gap |
|---|---|---|---|
| 1. Novelty unclear | **Major gap** | Contribution is bounded to a prototype and reproducible synthetic study; no algorithmic novelty is claimed | Systematic literature search and evidence-based comparison are needed to establish whether the integration is original |
| 2. Problem/objectives unclear | **Largely addressed** | Problem, aim, scope, and three research questions are explicit; the human-study question is labeled future work | Select the target contribution and venue; refine objectives to match it |
| 3. Method detail insufficient | **Partly addressed** | Equations, eligibility rules, selector utility, fallbacks, simulation design, and source-hash reports are documented | Freeze the actual provider/model, prompts, installed environment, and immutable release; complete deployment record |
| 4. Evaluation insufficient | **Partly addressed** | Reproducible synthetic evaluation now includes nine policies, five scenarios, paired candidate-level metrics, and uncertainty intervals | It is still synthetic only: no independent question ratings, real responses, valid outcome measure, or external benchmark |
| 5. State of art weak | **Major gap** | Adjacent and recent references are listed, with limits on comparison stated | Read full papers; systematically search interview-practice, scoring, adaptive assessment, and question-generation work; build a verified comparison |
| 6. Discussion limited | **Partly addressed** | Discussion interprets the target/coverage trade-off, estimator sensitivity, and simulation limitations | Expand after literature review; discuss independent expert or participant findings only if collected under approval |
| 7. Organization and presentation | **Partly addressed** | Draft follows a conventional paper structure and includes methods, results, limitations, and a reviewer crosswalk | Choose venue; apply its template, page limit, reference format, and final language edit |
| 8. References inadequate | **Major gap** | Foundational and selected 2024–2026 adjacent references are included | Verify bibliographic details, read cited work, and add relevant studies found through reproducible search |
| 9. Below conference standard | **Major gap for an empirical paper** | Claims are narrowed; synthetic-only evidence and ethics limits are explicit | Readiness depends on venue and contribution type; empirical claims need ethics-approved data, independent measures, stronger comparisons, and appropriate fairness analysis |

**Overall distance:** the draft is materially stronger as a transparent prototype/simulation report, but remains far from an empirical conference paper. Points 2 is largely addressed; points 3, 4, 6, and 7 are partial; points 1, 5, 8, and 9 remain major gaps. Synthetic tests improve reproducibility, not external validity. Whether a simulation/system paper is viable depends on a venue that accepts that contribution and a literature review that establishes its value.
