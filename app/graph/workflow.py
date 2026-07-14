from __future__ import annotations
import hashlib,time,uuid,re
from langgraph.graph import StateGraph,START,END
from app.config import Settings
from app.models.schemas import *
from app.guardrails.intake import parse_document
from app.agents.agents import extract_terms,build_risks,summarize,ollama_available
from app.services.policy_engine import load_policy,evaluate
from app.db.repository import Repository

IMPORTANT=["borrower_name","lender_name","loan_amount","currency","maturity_date","collateral","governing_law","loan_to_value_ratio","debt_service_coverage_ratio"]

def secure_intake(s): s["document"]=parse_document(s["data"],s["filename"],s["settings"]); s["warnings"]=s["document"].warnings; return s
def extraction_agent(s):
    last=""
    for attempt in range(s["settings"].max_retries+1):
        try: s["extraction"]=extract_terms(s["document"].text,s["settings"].ollama_model,last); s["retries"]=attempt; return s
        except Exception as e: last=f"Previous structured output was invalid: {type(e).__name__}"; s["retries"]=attempt
    s["llm_failed"]=True; s["warnings"].append("Extraction failed after one retry; human review is required.")
    s["extraction"]=ExtractionResult(terms=DealTerms(missing_fields=IMPORTANT),confidence=0,model_name=s["settings"].ollama_model); return s

def compliance_agent(s): return s

def policy_engine(s): s["compliance"]=evaluate(s["extraction"].terms,load_policy(s["settings"].policy_path)); return s

def risk_agent(s): s["risks"]=build_risks(s["compliance"],s["extraction"].terms); return s

def verification_node(s):
    terms=s["extraction"].terms; populated=[x for x in IMPORTANT if getattr(terms,x,None)]; covered=[x for x in populated if getattr(terms,x).evidence]
    issues=[]; unsupported=sum(not r.evidence for r in s["risks"])
    amounts=re.findall(r"Loan Amount:\s*[A-Z]{3}\s*([\d,]+)",s["document"].text,re.I); contradictions=int(len(set(amounts))>1)
    if contradictions: issues.append(VerificationIssue(code="CONTRADICTION",message="Contradictory loan amounts were found in the document.",severity=Severity.HIGH))
    if unsupported: issues.append(VerificationIssue(code="UNSUPPORTED_RISK",message="Risk findings without evidence were removed.",severity=Severity.HIGH,retry_node="risk_agent")); s["risks"]=[r for r in s["risks"] if r.evidence]
    missing=[x for x in IMPORTANT if not getattr(terms,x,None)]
    if missing: issues.append(VerificationIssue(code="MISSING_FIELDS",message="Important information is missing: "+", ".join(missing),severity=Severity.MEDIUM))
    coverage=len(covered)/len(populated) if populated else 0
    if coverage<1: issues.append(VerificationIssue(code="EVIDENCE_GAP",message="One or more extracted fields lack evidence.",severity=Severity.HIGH,retry_node="extraction_agent"))
    s["verification"]=VerificationResult(verified=not issues and not s.get("llm_failed"),evidence_coverage=coverage,contradiction_count=contradictions,unsupported_claim_count=unsupported,issues=issues); return s

def summary_agent(s):
    reasons=[]
    if s.get("llm_failed"): reasons.append("extraction invalid after retry")
    if s["warnings"]: reasons.append("secure-intake warning")
    if any(f.status==ComplianceStatus.FAIL and f.severity in {Severity.HIGH,Severity.CRITICAL} for f in s["compliance"]): reasons.append("high-severity policy failure")
    if not s["verification"].verified: reasons.append("verification failed")
    s["summary"]=summarize(s["extraction"],s["compliance"],s["risks"],s["verification"],list(dict.fromkeys(reasons))); return s

def human_review(s): return s

def route(s): return "human_review" if s["summary"].human_review_required else "final"

def final(s): return s

def build_graph():
    g=StateGraph(ReviewState)
    nodes=[("secure_intake",secure_intake),("document_parsing",lambda s:s),("extraction_agent",extraction_agent),("compliance_agent",compliance_agent),("policy_engine",policy_engine),("risk_agent",risk_agent),("verification_node",verification_node),("summary_agent",summary_agent),("human_review",human_review),("final",final)]
    for n,f in nodes:g.add_node(n,f)
    g.add_edge(START,"secure_intake"); chain=[x[0] for x in nodes[:8]]
    for a,b in zip(chain,chain[1:]):g.add_edge(a,b)
    g.add_conditional_edges("summary_agent",route,{"human_review":"human_review","final":"final"});g.add_edge("human_review","final");g.add_edge("final",END);return g.compile()

def run_review(data:bytes,filename:str,settings:Settings|None=None,repository:Repository|None=None)->ReviewReport:
    settings=settings or Settings(); ok,msg=ollama_available(settings.ollama_model)
    if not ok: raise RuntimeError(msg+f" Run: ollama pull {settings.ollama_model}")
    started=time.perf_counter(); rid=hashlib.sha256(data+filename.encode()).hexdigest()[:20]; trace=str(uuid.uuid4())
    result=build_graph().invoke({"data":data,"filename":filename,"settings":settings,"review_id":rid,"trace_id":trace,"retries":0,"warnings":[]},{"recursion_limit":settings.max_graph_steps})
    report=ReviewReport(review_id=rid,trace_id=trace,filename=result["document"].filename,document_hash=result["document"].document_hash,extraction=result["extraction"],compliance=result["compliance"],risks=result["risks"],verification=result["verification"],summary=result["summary"],review_status=ReviewStatus.NEEDS_REVIEW if result["summary"].human_review_required else ReviewStatus.APPROVED,warnings=result["warnings"],retries=result.get("retries",0),latency_ms=(time.perf_counter()-started)*1000)
    (repository or Repository(settings.database_path)).save_review(report);return report
