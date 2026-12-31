# Focused Related-Work Review: Adaptive Technical Interview Practice

> **Scope note:** This is a rapid, bounded scoping review, not an exhaustive systematic review or meta-analysis. It records source verification available on 2026-12-31. It does not establish novelty, and it does not support claims that GenAssess improves learning, interview performance, fairness, or hiring outcomes.

## Review question and scope

What peer-reviewed or proceedings literature is relevant to a practice-only prototype combining role/topic-conditioned question generation, candidate-local adaptation from a small history of rubric scores, and free-text technical-answer feedback?

The review separates five lines of evidence: (1) adaptive testing and learner modeling; (2) interview simulators and interview-like interactions; (3) open-response scoring; (4) question generation and quality; and (5) learning/practice outcomes. A paper's relevance to one line does not validate GenAssess's different population, task, model, scoring instrument, or outcomes.

## Search and screening method

- **Search date:** 2026-12-31.
- **Discovery indexes:** OpenAlex Works API and Crossref Works API; Semantic Scholar Graph API for DOI-level abstracts and publication metadata.
- **Verification:** DOI-specific metadata and accessible publisher/proceedings landing pages, including ACL Anthology, ACM, IEEE, Springer, IET, and Elsevier. Search snippets were not treated as findings.
- **Inclusion:** Journal articles or conference proceedings with clear relevance to at least one of the five evidence lines; prioritize 2020 onward while retaining foundational learner-modeling and retrieval-practice work. Publication status is labeled where it could not be independently confirmed.
- **Exclusion:** Product pages and unsupported product claims; do not treat a preprint as peer-reviewed solely because it has a DOI or arXiv identifier.
- **Limits:** This is a focused selection of 12 records, not an exhaustive retrieval set. Crossref requests hit rate limits and some publisher pages blocked access (403/406) or exposed only metadata/abstracts. The IET job-description record's abstract and peer-review process could not be verified. Full-text review remains incomplete for several items.

### Exact discovery queries

**OpenAlex `search=`**

1. `adaptive testing item selection education`
2. `computerized adaptive testing knowledge tracing education`
3. `job description interview question generation large language models`
4. `job description conditioned question generation`
5. `LLM-generated interview questions quality fairness`
6. `question generation large language model education`
7. `question generation evaluation quality fairness LLM educational`
8. `LLM automated scoring student answers computer science`
9. `mock interview practice simulator job interview training`

**Crossref `query.title=`**

1. `large language models automated scoring open ended answers`
2. `adaptive testing knowledge tracing education`
3. `interview simulator practice technical interview training`
4. `large language model automated essay scoring rubric`
5. `large language models question generation education evaluation`

Follow-up verification used DOI-specific metadata or abstracts. Query results are discovery aids; this search log is not a PRISMA flow or a complete database export.

## Selected evidence

| Study | Evidence and verified scope | Relevance to GenAssess | Boundary / caution |
|---|---|---|---|
| Corbett & Anderson (1995), “Knowledge tracing: Modeling the acquisition of procedural knowledge,” *User Modeling and User-Adapted Interaction*, 4(4), 253–278. [DOI](https://doi.org/10.1007/BF01099821) | Peer-reviewed foundational learner-modeling paper; DOI metadata verified. | Establishes prior work on modeling learning from response histories. | Does not validate LLM-generated items, interview practice, or a sparse rubric-score estimator. Publisher abstract was not retrievable in this pass. |
| Hong et al. (2023), “Search-Efficient Computerized Adaptive Testing,” *Proceedings of the 32nd ACM International Conference on Information and Knowledge Management*. [DOI](https://doi.org/10.1145/3583780.3615049) | Peer-reviewed conference record; abstract describes ability-informed item selection and a more efficient item search. | Relevant to adaptive item selection as a design problem. | Large item-bank search efficiency differs from GenAssess's candidate-local model and generated question pool; does not validate sparse score estimates. |
| Adiani et al. (2023), “Multimodal job interview simulator for training of autistic individuals,” *Assistive Technology*. [DOI](https://doi.org/10.1080/10400435.2023.2188907) | Peer-reviewed journal article; abstract describes a spoken-interaction interview simulator and a 23-person feasibility study. | A direct interview-practice-system analogue. | Not a technical-interview or LLM generation study; feasibility and potential are not controlled evidence of improved interview performance. |
| Kim et al. (2025), “LLM-as-an-Interviewer: Beyond Static Testing Through Dynamic LLM Evaluation,” *Findings of ACL 2025*, 26456–26493. [DOI](https://doi.org/10.18653/v1/2025.findings-acl.1357) | Peer-reviewed ACL Findings paper; ACL abstract describes multi-turn LLM interviews, feedback, and follow-up questions for evaluating models. | Relevant to interactive interviewing and feedback. | The interviewee is an LLM being evaluated, not a human practicing for employment; no candidate learning outcome. |
| Cohn et al. (2024), “A Chain-of-Thought Prompting Approach with LLMs for Evaluating Students’ Formative Assessment Responses in Science,” *Proceedings of the AAAI Conference on Artificial Intelligence*, 38(21). [DOI](https://doi.org/10.1609/aaai.v38i21.30364) | Peer-reviewed conference paper; abstract describes GPT-4 short-answer science assessment with human-in-the-loop scoring/explanations. | Relevant to rubric-like open-ended scoring and feedback workflows. | Middle-school science and human-in-the-loop setting differ from technical interview answers and autonomous candidate scoring. |
| Song et al. (2024), “Automated Essay Scoring and Revising Based on Open-Source Large Language Models,” *IEEE Transactions on Learning Technologies*, 17, 1880–1890. [DOI](https://doi.org/10.1109/TLT.2024.3396873) | Peer-reviewed journal article; abstract reports comparisons using 600 human-scored essays. | Useful precedent for comparing automated scores with human scores and testing prompts. | Essays are not technical answers; results do not establish GenAssess rubric reliability, fairness, or small-history adaptation. |
| Ölvecký et al. (2025), “Automated assessment of open-ended computer science questions using large language models,” *2025 International Conference on Emerging eLearning Technologies and Applications*. [DOI](https://doi.org/10.1109/ICETA67772.2025.11280262) | Conference/IEEE metadata verified; abstract describes 50 student responses and binary correctness classification with embedding and LLM methods. | Closest selected record for open-ended computer-science answer assessment. | Small dataset and binary labels do not establish nuanced rubric scoring, calibrated feedback, fairness, or candidate-local adaptation. |
| Cao & Wang (2021), “Controllable Open-ended Question Generation with A New Question Type Ontology,” *Proceedings of ACL 2021*. [DOI](https://doi.org/10.18653/v1/2021.acl-long.502) | Peer-reviewed ACL paper; abstract describes a question-type ontology, a labeled dataset, and human ratings of answerability, scope coverage, and overall quality. | Provides concrete question-quality dimensions beyond fluency. | Not LLM- or job-description-conditioned and not a technical-interview or fairness evaluation. |
| Ling & Afzaal (2024), “Automatic question-answer pairs generation using pre-trained large language models in higher education,” *Computers and Education: Artificial Intelligence*, 6, 100252. [DOI](https://doi.org/10.1016/j.caeai.2024.100252) | Peer-reviewed journal metadata verified; accessible abstract describes comparisons among pipeline, joint, and multi-task approaches across three courses. | Adjacent LLM question-answer generation work. | Educational QA generation differs from role/topic-conditioned technical interviewing; abstract retrieval was incomplete, so no comparative outcome claim is made here. |
| Ahmed et al. (2025), “Automated question generation from job descriptions using large language models: an evaluation of role-fit and fairness,” *IET Conference Proceedings*. [DOI](https://doi.org/10.1049/icp.2025.1174) | DOI resolver verifies title, authors, venue, and publication date. | The title identifies the closest selected job-description-conditioned question-generation topic. | Abstract/full text and peer-review process were not verified; title/metadata alone cannot substantiate methods, findings, role-fit, or fairness. |
| Lyu et al. (2024), “Evaluating the Effectiveness of LLMs in Introductory Computer Science Education: A Semester-Long Field Study,” *Proceedings of the 2024 ACM Conference on Learning @ Scale*. [DOI](https://doi.org/10.1145/3657604.3662036) | Peer-reviewed conference article; abstract describes a 50-student semester-long comparison of a programming tutor and control, with course outcomes. | A reminder to evaluate outcomes over time against a comparator rather than infer learning from generated scores. | Introductory programming support is not adaptive interview practice or interview transfer. |
| Roediger & Karpicke (2006), “Test-Enhanced Learning: Taking Memory Tests Improves Long-Term Retention,” *Psychological Science*, 17(3), 249–255. [DOI](https://doi.org/10.1111/j.1467-9280.2006.01693.x) | Peer-reviewed foundational retrieval-practice study; abstract describes experiments comparing repeated recall tests and restudy. | Suggests retrieval practice as a plausible learning mechanism for practice questions. | Does not validate generated interview questions, adaptive sequencing, feedback, or technical-interview transfer. |

Two additional works already in the manuscript are adjacent surveys: Abdelrahman et al. (2023), “Knowledge Tracing: A Survey” ([DOI](https://doi.org/10.1145/3569576)); Shen et al. (2024), “A Survey of Knowledge Tracing: Models, Variants, and Applications” ([DOI](https://doi.org/10.1109/TLT.2024.3383325)); and Oliveira et al. (2026), “Automatic Question Generation with Large Language Models: A Survey” ([DOI](https://doi.org/10.1145/3832773)). Crossref metadata for Oliveira et al. reports a PRISMA review of 132 educational AQG studies published 2023–2025. These surveys are taxonomic context, not head-to-head system baselines.

## Synthesis and implications

The reviewed evidence supports several research-design choices, but not GenAssess's effectiveness claims:

1. **Adaptation:** Computerized adaptive testing and knowledge tracing are established adjacent areas. They rely on specific item/response and estimation assumptions; the reviewed evidence does not establish reliable topic mastery estimates from five unvalidated LLM scores.
2. **Answer evaluation:** Open-ended science, essay, and CS assessment studies show that LLM scoring is an active research area. The closest selected technical-domain record uses a small dataset and binary correctness classification, not the current multi-band score-and-feedback rubric. GenAssess needs blinded human ratings, agreement/error analysis, and independent validation before scores can be interpreted as competence.
3. **Question quality:** The reviewed question-generation work evaluates properties such as answerability, scope, role/topic fit, and fairness. GenAssess's schema checks establish structure, not correctness or pedagogical quality. Independent subject-matter review remains necessary.
4. **Learning outcomes:** Interview-simulator feasibility, programming-course field studies, and retrieval-practice experiments use outcomes outside GenAssess's synthetic score generator. They motivate a future comparison and held-out learning measure but cannot transfer their results to GenAssess.
5. **Novelty:** The search did not identify a directly verified study combining LLM-generated role/topic-conditioned technical interview practice with candidate-local selection based on a handful of rubric scores. This is a search observation, not proof of novelty; full systematic searching, backward/forward citation tracing, and full-text comparisons remain required.
6. **Employment boundary:** None of the selected records validates GenAssess for hiring decisions. Keep product claims and research scope limited to practice.

## Readiness and next literature-review work

This review partly addresses the manuscript's state-of-the-art and reference gaps by adding a direct interview-practice analogue, recent work on LLM interview interactions, open-ended CS assessment, and an on-topic job-description generation record. It does **not** close the novelty gap: the target venue is unspecified, the search is bounded, some publisher content was inaccessible, and several papers have only had metadata or abstracts checked.

Before describing the search as systematic or submitting:

- Choose the target venue and define date, language, document-type, and subject-area eligibility.
- Export complete results from the venue's required scholarly databases; deduplicate records and report screened/included counts and exclusion reasons.
- Search references and citing papers of the most directly related work.
- Read full texts of all included studies, especially Ahmed et al., Ling and Afzaal, and technical open-response scoring work.
- Expand the comparison table with data, model inputs, adaptation target, participants, independent outcomes, baselines, fairness analysis, and limitations.
- Preserve search exports, screening decisions, and the final version/commit as research artifacts.
