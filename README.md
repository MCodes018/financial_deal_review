# Financial Deal Review Agent

A multi-agent AI system that assists analysts in reviewing commercial loan agreements by extracting key deal terms, evaluating them against internal lending policies, identifying potential risks, and generating a structured review memorandum.

This project is intended for educational purposes only. It does not approve or reject loans automatically and always escalates incomplete or uncertain cases for human review.

---

## Features

- Upload PDF or TXT commercial loan agreements
- Extract key financial and contractual terms
- Rule-based compliance checking
- Risk identification
- Evidence-backed extraction
- Human review workflow
- Evaluation framework
- Monitoring dashboard

---

## Architecture

```
User
   │
   ▼
Document Upload
   │
   ▼
Guardrails
(File validation + Prompt Injection Detection)
   │
   ▼
Extraction Agent
   │
   ▼
Policy Evaluation Agent
   │
   ▼
Risk Analysis Agent
   │
   ▼
Verification Agent
   │
   ▼
Review Summary
   │
   ▼
Human Review
```

---
## Agentic Architecture

The application uses a LangGraph-orchestrated multi-agent workflow. Each agent
has a narrow responsibility and exchanges validated Pydantic objects through a
shared review state.

| Agent / Stage | Responsibility |
|---|---|
| Extraction Agent | Extracts deal terms and supporting evidence from the uploaded agreement |
| Compliance Agent | Maps extracted terms to applicable policy rules |
| Policy Engine | Performs deterministic numerical and required-field checks |
| Risk Agent | Converts policy findings into structured financial and documentation risks |
| Verification Agent | Checks missing fields, unsupported claims, contradictions and evidence coverage |
| Summary Agent | Produces the final review memorandum using verified findings |
| Orchestrator | Controls execution order, retries, escalation and completion status |

The current implementation uses in-process agent coordination rather than
separately deployed agents or a formal A2A protocol.

---
## Current Scope

This submission implements a focused commercial-loan review workflow with:

- PDF and TXT document intake
- prompt-injection and file-validation guardrails
- hybrid deterministic and LLM-based term extraction
- five illustrative lending-policy rules
- evidence-backed compliance findings
- verification and human-review escalation
- SQLite monitoring and audit records
- synthetic and annotated public-document evaluation

The project is a local proof of concept and decision-support tool. It does not
provide authentication, encrypted document storage, formal A2A communication,
cloud deployment or automated loan approval.

## Tech Stack

| Component | Purpose |
|-----------|---------|
| Python | Core application |
| Streamlit | User interface |
| LangChain | LLM orchestration |
| Ollama (Qwen2.5:7B) | Local LLM inference |
| Pydantic | Structured outputs |
| SQLite | Review persistence |
| PyMuPDF | PDF parsing |

---

## Running

```bash
pip install -r requirements.txt

streamlit run main.py
```

Ensure Ollama is running:

```bash
ollama pull qwen2.5:7b
```

---

## Evaluation

The project supports two evaluation modes.

- Synthetic benchmark using annotated sample agreements
- Public document evaluation using manually annotated SEC filings

Metrics reported include:

- Extraction Accuracy
- Compliance Accuracy
- Risk Precision
- Risk Recall
- Evidence Coverage
- Escalation Accuracy

---
## Evaluation Results

The system was evaluated on five synthetic cases and one manually annotated
public SEC credit agreement.

### Public agreement

| Metric | Result |
|---|---:|
| Extraction accuracy | 83.3% |
| Compliance accuracy | 100.0% |
| Evidence coverage | 100.0% |
| Workflow completion | Passed |
| Escalation accuracy | Passed |
| Risk precision / recall | Not scored; no labelled or generated risks |

The public evaluation correctly extracted five of six annotated fields:
borrower, administrative agent, currencies, facility type and agreement date.
The interest-rate structure was not extracted.

The review was correctly escalated because important financial terms were
missing from the selected agreement excerpt.

---
## Limitations

- The lending policies are illustrative and do not represent a real bank.
- The public evaluation currently covers one agreement and six annotated fields.
- Local inference with Qwen2.5:7B can be slow on dense legal documents.
- Deterministic patterns currently support common agreement wording and may need
  adaptation for other document structures.
- Prompt-injection detection is heuristic.
- The application is intended for decision support, not automated lending decisions.

---

## Repository Structure

```
app/
evaluation/
data/
main.py
README.md
```
