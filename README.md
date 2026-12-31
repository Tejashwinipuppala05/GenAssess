# GenAssess

GenAssess includes a FastAPI backend and a Next.js, React, TypeScript, and Tailwind CSS frontend. Users choose whether they are looking for a job or hiring before signing in. Recruiters can submit company details for registry checks and admin review before publishing jobs.

## Authentication features

- Account registration with validated name, email, and password.
- Candidate/job seeker and recruiter/hiring account selection.
- Optional Google sign-in through Supabase Auth.
- Optional mobile number collected as a contact detail (no paid SMS verification).
- Argon2 password hashing; only the password hash is stored.
- JWT session cookie marked HttpOnly, SameSite=Lax, and Secure when configured.
- SQLite-backed users and revocable login sessions.
- Protected `GET /auth/me`, plus register, login, and logout endpoints.
- Login/Register pages and a session-checked dashboard.
- Manual CIN/MCA or GSTIN verification, followed by website and LinkedIn review.
- Recruiter job publishing endpoints blocked until the company is approved.
- Admin review queue restricted to `VERIFICATION_ADMIN_EMAILS`.

## Requirements

- Python 3.10+
- Node.js 20.9+
- npm

## Backend setup and run (PowerShell)

From the project root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
python -c "import secrets; print(secrets.token_urlsafe(48))"
# Put the generated value on the JWT_SECRET= line in .env; keep this file private.
# For local HTTP development, set COOKIE_SECURE=false in .env.
.\.venv\Scripts\python.exe -m uvicorn app:app --reload
```

Keep this terminal open. The backend loads `.env`, validates the JWT secret, and creates the SQLite database and tables at startup. `JWT_SECRET` must be a random value of at least 32 bytes. Keep it stable between restarts so existing sessions remain valid. The example sets `COOKIE_SECURE=false` only for local HTTP; use `true` when serving over HTTPS.

For model-generated technical interview questions and AI-assisted answer evaluation, configure `OPENAI_API_KEY`, `OPENAI_BASE_URL`, and `OPENAI_MODEL` in the private backend `.env`. The configured model is accessed through its OpenAI-compatible endpoint. It generates a question, key concepts, and ideal answer for the role, topic, and target difficulty; the backend validates the structure and persists the question with the session. The frontend shows whether a question came from the model or curated-bank fallback. Free-text evaluation uses a defined four-band technical rubric, temperature 0, and strict response-field validation; provider or parse failures are logged and clearly labeled as rule-based fallback. Model output may still be inaccurate and should be reviewed; the configured hosted model is pretrained, not trained by GenAssess.

The technical interview also offers optional, candidate-specific adaptation. Candidates explicitly opt in per session; only that candidate's opted-in free-text answers scored by the LLM evaluator are eligible. Multiple-choice and rule-based scores are excluded, and candidate data is neither shared across accounts nor sent to Gemini for this learner model. A hierarchical Beta score-estimation model uses fractional scores from 0 to 1, pools sparse topic/difficulty groups toward the candidate's other eligible history, and uses uncertainty-aware exploration when selecting what to practice next. It becomes active after five eligible answers; until then the heuristic remains in use. This is a personalized prototype, not a validated interview or hiring model: labels come from an unvalidated LLM evaluator, and the model has not been evaluated on independent candidate data.

To enable Google sign-in, create a Supabase project and set `SUPABASE_URL` and `SUPABASE_ANON_KEY` in `.env`. Configure the Google provider in Supabase Auth and allow `http://localhost:3000/auth/callback` as a redirect URL. Use the same project URL and publishable/anon key in `frontend/.env.local` as `NEXT_PUBLIC_SUPABASE_URL` and `NEXT_PUBLIC_SUPABASE_ANON_KEY`. Supabase provider buttons remain unavailable until those frontend values are set. The backend validates the Supabase access token with the Supabase Auth user endpoint, then issues GenAssess's HttpOnly session cookie. Email/password sign-in works without an external provider. Phone numbers are optional contact details; SMS OTP is intentionally not used to avoid SMS charges. Hosted free-tier limits apply and may change.

Company verification uses no third-party registry API. Recruiters submit a CIN or GSTIN, website, and LinkedIn URL; a reviewer checks the identifier in the official MCA/GST portals and manually reviews the social links. Set `VERIFICATION_ADMIN_EMAILS` to a comma-separated list of reviewer account emails. Reviewers sign in to GenAssess and open `/admin/verifications`. This trades API fees for manual review time.

## Frontend setup and run

Open a second PowerShell terminal at the project root:

```powershell
if (!(Test-Path frontend\.env.local)) { Copy-Item frontend\.env.example frontend\.env.local }
Set-Location frontend
npm install
npm run dev
```

Open `http://localhost:3000`. The frontend sends credentialed requests to `http://localhost:8000` by default. To use a different backend URL, set `NEXT_PUBLIC_API_URL` in `frontend/.env.local` and restart Next.js.

## Test authentication

Run the tests from the project root:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

The tests cover registration and duplicate emails, optional phone contact validation, request validation, hashed password storage, cookie-based login, protected `/auth/me`, logout revocation, rejected cross-origin writes, role migration, manual company review, and server-side job-posting enforcement.

The API returns user details but not password hashes or bearer tokens. The JWT is held in the HttpOnly cookie, so frontend JavaScript cannot read or store it. Logout revokes the corresponding session in SQLite and clears the cookie.

## Candidate and recruiter roles

At the start, choose “I'm looking for a job” or “I'm hiring”; the selected role is stored when the account is created and is not overwritten on later sign-ins. Recruiter accounts can use the dashboard, but cannot publish jobs until a reviewer manually checks the company identifier and approves its profile. To promote an existing local account during development, use this backend-operator command:

```powershell
.\.venv\Scripts\python.exe -m scripts.set_user_role recruiter@example.com RECRUITER
```

The script updates the server-side SQLite record and is not exposed as an API route. Login and `/auth/me` return the stored role, while each dashboard and recruiter API endpoint independently checks the current database role against the HttpOnly session.

Job seeker login opens `/candidate/dashboard`; candidate practice starts at `/candidate/practice`. The candidate flow links to `/candidate/practice/aptitude` for instructions, `/candidate/practice/aptitude/test?sessionId=...` for an assessment, `/candidate/practice/aptitude/result?sessionId=...` for results, and `/candidate/practice/history` for session history. Role-protected pages redirect unauthenticated users to sign-in and users with the other role to their own dashboard.

Hiring team login opens `/recruiter/dashboard`; company verification is at `/recruiter/company-verification`, and job posting is at `/recruiter/jobs/new`. `/recruiter/applicants` and `/recruiter/evaluation` are role-protected Coming Soon pages; application tracking and recruiter interview evaluation do not have backend implementations yet. The API enforces company approval even if a recruiter bypasses the frontend.

To test both roles locally, create a job seeker account and a separate hiring account from the role-selection page. For admin review, add the reviewer's email to `VERIFICATION_ADMIN_EMAILS`, sign in with that email, and open `/admin/verifications`.

## Candidate aptitude practice (Round 1)

The candidate practice flow currently implements only Aptitude & Reasoning:

1. Open `/candidate/practice` and choose target role, company type, and experience level.
2. Review the assessment structure at `/candidate/practice/aptitude`.
3. Start or resume a timed attempt at `/candidate/practice/aptitude/test?sessionId=...`.
4. Submit the test or let the server-enforced deadline expire; review deterministic scoring and topic/difficulty analysis at `/candidate/practice/aptitude/result?sessionId=...`.

The backend keeps three layers separate: `src/aptitude/bank.py` defines question content and metadata; `src/aptitude/selection.py` selects a category-balanced, difficulty-balanced set; `src/aptitude/routes.py` creates and evaluates persisted sessions. The SQLite tables `aptitude_questions`, `aptitude_practice_sessions`, `aptitude_session_questions`, and `aptitude_practice_answers` retain the bank, delivered question set, answer/review state, timestamps, and results. Correct answers are not returned while a session is in progress. Startup seeds the bank idempotently and only updates an existing question definition if no session has used it, preserving historic results.

The current aptitude bank retains 71 original GenAssess-authored questions. IndiaBix and similar placement-test resources informed topic organization and common patterns only; their questions were not scraped or copied. The supplied Hugging Face `Prathamesh25/aptitude-qa-dataset` was inspected directly: all 1,769 rows use chat-style question/solution messages and do not provide the four answer choices required by the live aptitude session schema. We did not invent distractors or import those records into the aptitude selector. The Hugging Face dataset card and README declare Apache-2.0.

By default, each session has 20 questions (8 quantitative, 6 logical, 6 verbal) with an Easy/Medium/Hard distribution of 30/50/20. To configure the structure, set these optional JSON environment variables in the backend `.env`:

```dotenv
APTITUDE_CATEGORY_COUNTS='{"Quantitative Aptitude":8,"Logical Reasoning":6,"Verbal Ability":6}'
APTITUDE_DIFFICULTY_DISTRIBUTION='{"Easy":30,"Medium":50,"Hard":20}'
```

Counts must use supported categories and total no more than 80; the difficulty percentages must total 100. Topic performance increases future selection weight for weaker topics. Overall past accuracy and experience level shift the difficulty distribution in bounded increments. Previously unseen questions are preferred before previously delivered questions; questions are authored for GenAssess and are not scraped from third-party question sites. Session timestamps and answer persistence are server-side, and expired attempts are automatically finalized when accessed or submitted.

Run aptitude and existing backend tests from the project root:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Run frontend quality checks from `frontend`:

```powershell
npm run lint
npx tsc --noEmit
npm run build
```

## Practice rounds and question banks

The candidate flow includes the persisted aptitude assessment and adaptive technical interview. Technical, coding, and behavioral question-bank practice is also exposed through the candidate practice API and frontend. Typed banks under `src/question_banks/` share question ID, prompt, category, topic, difficulty, source, and license metadata. Optional fields support explanations, coding reference solutions and test cases, and behavioral follow-up/evaluation dimensions.

| Round | Current bank | Source and handling |
| --- | ---: | --- |
| Aptitude & Reasoning | 221 | 71 original questions plus 150 validated multiple-choice records imported from an Apache-2.0 dataset; records without four usable choices or a single answer key were excluded. |
| Technical Concepts | 1,593 | Validated technical interview Q&A records from the MIT-licensed FAQGURU repository. |
| Coding Challenge | 120 | Sanitized MBPP train tasks; task IDs, reference solutions, tests, source, attribution, and CC-BY-4.0 metadata are retained. |
| Behavioral / HR | 70 | Original GenAssess prompts across ten categories, with structured follow-up dimensions and evaluation criteria. |

`src/question_banks/source_audit.py` records the source revisions, licenses, inspected/imported/filtered counts, and selection decisions. Stack Overflow is not copied into the technical bank: a public post sample contains HTML, tags, and a post-specific content license, while the official licensing page documents date-dependent CC BY-SA terms. The data.stackexchange.com interface returned HTTP 403 during inspection, so a public Stack Exchange API question sample and official licensing guidance were used instead. HumanEval's MIT license and prompt/solution/test schema were inspected, but its 164-task set was not imported; MBPP is the initial coding source.

MBPP reference solutions and test cases are stored as question-bank data. Coding practice includes a Python test-runner endpoint; it is not an isolated security sandbox and should not be exposed to untrusted users in a production deployment without additional isolation.

To run focused bank and aptitude validation:

```powershell
.\.venv\Scripts\python.exe -m pytest tests\test_question_banks.py tests\test_aptitude.py -q
```

### Reproducible technical-selector evaluation

Run the offline, seeded policy-alignment benchmark from the repository root:

```powershell
.\.venv\Scripts\python.exe -m scripts.evaluate_technical_selector --trials 1000 --seed 2026 --json-out reports\technical-selector.json
```

It compares the adaptive selector against uniform-random and target-difficulty-only policies over repeated one-step recommendations for a fixed synthetic history. The JSON report records the seed, scenario, question-bank count and SHA-256, target-difficulty match rate, weak-topic recommendation rate, preferred-role-category rate, and question diversity. Repeating the same command against an unchanged bank produces the same report. Run its unit tests with:

```powershell
.\.venv\Scripts\python.exe -m pytest tests\test_technical_adaptive.py -q
```

This benchmark evaluates only the original cold-start heuristic's alignment with its declared preferences. It does not evaluate the candidate-specific learner model or quality of LLM-generated questions, and does not demonstrate improved learning, hiring outcomes, assessment validity, fairness, or superiority for real candidates. Such claims require independent question review and a separately designed study with participants, a validated protocol, and appropriate baselines. See [INTERVIEW_NOTES.md](./INTERVIEW_NOTES.md) for method details, benchmark results, research framing, literature starting points, and evaluation requirements. GenAssess uses a hosted pretrained LLM for question generation and an opt-in, per-candidate Bayesian score estimator for personalization after sufficient eligible answer data; it does not train or fine-tune a shared foundation model.

An additional seeded simulation compares the candidate-specific score estimator with prediction baselines and compares nine selection policies (personalized, cold-start heuristic, uniform random, balanced fixed curriculum, bank-order fixed sequence, difficulty-only, role-only, and two heuristic ablations) under explicitly synthetic candidate profiles. Policy outcomes share deterministic per-question synthetic scores to support paired comparisons. It reports held-out score-prediction RMSE, target-score distance, simulated scores, topic/difficulty coverage, and candidate-cluster bootstrap intervals:

```powershell
.\.venv\Scripts\python.exe -m scripts.evaluate_personalized_selector --candidates 200 --episodes 30 --seed 2026 --json-out reports\personalized-selector-simulation.json
```

This simulation is a software test under chosen assumptions, not real candidate evidence. Do not use it to claim predictive validity or educational benefit.

Probe sensitivity to alternative synthetic assumptions (topic-dominant, difficulty-dominant, inverted-difficulty, and homogeneous profiles) with:

```powershell
.\.venv\Scripts\python.exe -m scripts.evaluate_personalized_selector --scenario-suite --candidates 200 --episodes 30 --seed 2026 --json-out reports\personalized-selector-sensitivity.json
```

The sensitivity suite remains synthetic and is not a substitute for independent validation. The current research manuscript draft and reviewer-point crosswalk are in [`docs/research/MANUSCRIPT_DRAFT.md`](./docs/research/MANUSCRIPT_DRAFT.md); it explicitly identifies the evidence and literature work still needed before conference submission.
See the [publication-readiness checklist](./docs/research/PUBLICATION_READINESS.md) for the concrete gates that remain before an empirical paper can be submitted.

### Research preparation and ethics gate

The consented expert-question-review workflow is **disabled by default** and is preparation-only. Do not enable it, recruit participants, or collect study data until institutional approval is documented and the approved protocol, consent text, reviewer list, provider disclosures, and retention/deletion terms are finalized. Draft materials are in [`docs/research/`](./docs/research/): the protocol, participant consent form, and question-review rubric are not approved forms.

The server reports research participation as enabled only when `RESEARCH_DATA_COLLECTION_ENABLED=true` and all of the following are configured: `RESEARCH_APPROVAL_REFERENCE`, `RESEARCH_CONSENT_VERSION`, `RESEARCH_PROTOCOL_VERSION`, `RESEARCH_RUBRIC_VERSION`, `RESEARCH_RETENTION_STATEMENT`, `RESEARCH_CONSENT_TEXT`, `RESEARCH_REVIEWER_EMAILS` (comma-separated allowlist), and a random `RESEARCH_REVIEWER_HASH_SALT` of at least 32 characters. These settings are **not approval verification**; the responsible institution must authorize and verify their use. Keep the hash salt secret and stable for the study. Use a reviewed, complete consent document as the consent text; include the external model provider's name, data handling, contacts, risks, retention, withdrawal deadline, and ethics approval details.

Candidates opt in separately for each interview session. Expert review exposes generated question text and limited question metadata, not candidate identity or answers. Withdrawal marks consented sessions ineligible and deletes their linked expert ratings; it does not delete ordinary product practice history. Reviewer endpoints are `/research-review/questions` and `/research-review/questions/{review_id}/ratings`; access is limited to authenticated emails in the configured allowlist. Do not enable collection based on the draft documents alone.

## Existing interview logic

`app.py` starts the FastAPI backend; it no longer launches a Gradio interface. The older in-memory domain prototype in `src/interview.py` is separate from the authenticated dashboard. The configured question generator and answer evaluator are used by the persisted technical interview flow.
