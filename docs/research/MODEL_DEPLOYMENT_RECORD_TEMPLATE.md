# GenAssess Model Deployment Record

> **Template — incomplete and not approval to collect research data.** Create one completed, dated copy for each study deployment. Never include API keys, access tokens, candidate answers, or other participant data in this record.

## Status

- Record version:
- Date completed:
- Study / deployment identifier:
- Responsible technical contact:
- Protocol version:
- Ethics approval reference (if applicable):
- Deployment status: `not configured` / `test only` / `approved study deployment`

## Provider and endpoint

- Provider / organization:
- API product and API version:
- Endpoint base URL (omit credentials, query parameters, and secret paths):
- Hosting region and data location:
- Exact model or deployment identifier returned/configured:
- Model revision or snapshot, if provider exposes one:
- Date verified:
- Provider documentation and terms URLs, with access/retrieval date:

The repository currently uses the OpenAI Python client with an OpenAI-compatible chat-completions API. `OPENAI_BASE_URL` is optional and `OPENAI_MODEL` defaults in code to `gpt-4o-mini`; environment configuration may replace either value. These defaults are not evidence of the provider, model revision, endpoint, or region used by a particular deployment.

## Model calls and data sent

Record each enabled call separately. Do not assume that one provider setting means only one model operation is active.

| Operation | Model / endpoint | Temperature and other parameters | Request data sent | Response format / validation | Fallback |
|---|---|---|---|---|---|
| Technical question generation | | Repository default temperature: 0.4 | Role, topic, difficulty, job description (if supplied), and excluded questions for the session | JSON object with prompt, 3–5 key concepts, ideal answer; backend validates fields and lengths | Curated local question bank |
| Free-text answer evaluation | | Repository default temperature: 0 | Question, expected concepts, reference answer, candidate answer | JSON object with score and feedback fields; backend validates exact keys and value types | Logged rule-based score |
| Aptitude distractor generation (if enabled) | | Repository default temperature: 0.3 | Record the exact request fields from the deployed implementation | Record validation and response handling | Record deployed fallback |

Confirm the actual request payloads and active routes against the exact release before study use. Document whether payloads can contain personal or identifying information, and exclude such information unless specifically approved.

## Prompt and application snapshot

- Git commit or immutable release identifier:
- Source archive checksum:
- Exact prompt/template files and hashes (include system and user message construction):
- Output schema / validator version:
- Relevant feature flags and fallback behavior:
- Synthetic/evaluation report identifiers, if used:

Do not treat a temperature setting as a determinism guarantee. Record provider-side model changes or aliases that may change behavior without a code release.

## Software environment

- Python version and implementation:
- Operating system / container image digest:
- Installed Python package lock or complete environment export:
- Frontend Node.js version:
- Frontend package lock checksum:
- Build and test commands, with results:

The repository's `requirements.txt` uses version ranges rather than exact Python package pins. A study artifact must capture the installed versions or add and validate an appropriate lock/constraints artifact. Do not represent a developer environment as the study deployment environment.

## Provider data processing and retention

Verify from the applicable contract and provider documentation; do not infer these answers from API behavior or a product's general privacy page.

- Are prompts and outputs retained? For how long, and for what purposes?
- Are prompts or outputs used for model training or service improvement?
- Can retention/training be disabled, and is that setting active for this account?
- Is data used for abuse monitoring? What retention applies?
- Which subprocessors may process requests?
- Data residency, transfer mechanism, and deletion process:
- Data processing agreement / institutional review:
- Evidence URLs or contract references and verification date:

## Sign-off and release gate

- Technical configuration independently verified:
- Data-protection / institutional review completed:
- Prompts and payloads reviewed against the approved protocol and consent:
- Confirmed no secrets or participant data are stored in this record:
- Approver, role, and date:

Do not enable research collection based on a completed technical record alone. Keep research collection disabled until the responsible institution confirms written approval, finalized study materials, provider processing terms, and deployment controls.
