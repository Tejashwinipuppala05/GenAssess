# GenAssess Publication Readiness Checklist

> **Current disposition: not ready for submission as an empirical research paper.** This checklist distinguishes work completed in the repository from evidence that cannot be created by implementation or synthetic simulation.

## Addressable in this repository

- [x] Define a narrow technical-practice prototype scope; exclude unsupported hiring-decision claims.
- [x] Describe the model, data eligibility, selector utility, fallbacks, and persistence.
- [x] Provide a reproducible synthetic comparison with named prediction and selection baselines.
- [x] Add scenario sensitivity checks and paired per-candidate comparisons.
- [x] Compare nine synthetic selection policies, including fixed-curriculum, random, single-factor, and ablation controls.
- [x] Specify an explicit free-text scoring rubric, strict LLM response validation, and logged fallback behavior.
- [x] Keep personalization opt-in separate from research participation; research gate defaults off.
- [x] Provide draft study protocol, consent form, question-review rubric, and manuscript.
- [x] Re-run the full backend test suite and both final simulation commands; validate report JSON and source hashes.
- [x] Verify documented simulation metrics against the regenerated JSON artifacts.
- [ ] Archive the environment and reports with an immutable commit/release identifier; confirm the working tree is the version intended for archival release.
- [x] Document the current evaluator rubric, temperature, response validation, and fallback method.
- [x] Add a deployment-record template identifying the provider, model, endpoint, prompt, environment, request-data, and retention facts that must be captured.
- [ ] Complete [MODEL_DEPLOYMENT_RECORD_TEMPLATE.md](./MODEL_DEPLOYMENT_RECORD_TEMPLATE.md) against the exact study deployment, including provider terms and installed package versions.
- [ ] Read the full cited papers and replace the initial related-work list with a reproducible search and comparison table.
- [ ] Apply the selected conference template, reference style, page limit, and artifact/reproducibility checklist.

## Required before any human-subject research

- [ ] Name the responsible institution, principal investigator, ethics committee, and protocol identifier.
- [ ] Obtain written ethics approval and confirm whether the planned activity is research involving human participants.
- [ ] Finalize approved consent, withdrawal deadline, data-retention/deletion, access-control, breach-response, and external-LLM disclosures.
- [ ] Freeze the expert rubric, rating anchors, reviewer training, sampling plan, primary outcome, missing-data handling, and statistical analysis plan.
- [ ] Identify and authorize reviewers; test the consent and withdrawal lifecycle on a non-production test database.
- [ ] Define participant recruitment, inclusion/exclusion, sample-size rationale, compensation, and safeguards against employment-related coercion.
- [ ] Keep collection disabled until all approval and governance requirements are independently verified.

## Required before empirical effectiveness claims

- [ ] Obtain a sufficiently powered, consented dataset under the approved protocol.
- [ ] Use independent scoring of free-text responses with blinded raters and pre-specified inter-rater reliability.
- [ ] Evaluate question correctness, clarity, answerability, difficulty fit, role relevance, and bias/safety with independent subject-matter experts.
- [x] Compare with fixed-sequence, random, difficulty-only, role-only, and heuristic-ablation controls in synthetic simulations.
- [ ] Compare against appropriate published or validated systems on independently collected task-relevant data.
- [ ] Pre-register hypotheses and analysis; hold out candidates and/or questions to prevent leakage.
- [ ] Use a held-out assessment or another outcome independent of the model's own generated scores to measure learning.
- [ ] Analyze subgroup effects, exposure, missingness, and differential item functioning where justified and ethically approved.
- [ ] Report effect sizes, uncertainty, negative results, protocol deviations, and limitations; do not infer hiring validity from practice scores.

## Scope decisions for a submission

The current manuscript draft is limited to adaptive technical interview **practice**. The behavioral bank in `src/question_banks/behavioral.py` and recruiter workflows are not evaluated. A paper retaining “intelligent recruitment” in its title would need a separate, validated, legally and ethically reviewed evaluation of recruiter decision support. Do not use hiring language for the current technical-practice simulation.

The novelty claim remains unestablished until a systematic review compares the proposed integration with directly related interview-preparation, job-description-conditioned generation, and adaptive assessment systems. If no human study is possible before a deadline, consider a software/system-description or simulation-method paper only if the venue accepts that contribution and the paper clearly labels the work as a prototype with synthetic-only results.
