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

## Repository Structure

```
app/
evaluation/
data/
main.py
README.md
```