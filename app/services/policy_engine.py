import yaml
from pydantic import BaseModel,Field
from app.models.schemas import *
class Policy(BaseModel): policy_name:str; version:str; disclaimer:str; rules:list[PolicyRule]=Field(min_length=5,max_length=5)
def load_policy(path:str)->Policy:
    with open(path,encoding="utf-8") as f: return Policy.model_validate(yaml.safe_load(f))
def _raw(terms:DealTerms,field:str):
    item=getattr(terms,field,None); return item.value if item else None,item.evidence if item else []
def evaluate(terms:DealTerms,policy:Policy)->list[ComplianceFinding]:
    findings=[]
    for r in policy.rules:
        value,evidence=_raw(terms,r.field); status=ComplianceStatus.UNEVALUABLE; why="Information is missing; the rule cannot be evaluated."
        if r.type=="numeric" and value is not None:
            ok=float(value)<=float(r.threshold) if r.operator=="le" else float(value)>=float(r.threshold)
            status=ComplianceStatus.PASS if ok else ComplianceStatus.FAIL; why=f"Observed {value} {'meets' if ok else 'does not meet'} the illustrative threshold {r.threshold}."
        elif r.type=="required":
            ok=value not in (None,""); status=ComplianceStatus.PASS if ok else ComplianceStatus.FAIL; why="Required term is present." if ok else "Required term is missing."
        elif r.type=="allowed" and value is not None:
            ok=str(value).casefold() in {str(x).casefold() for x in r.threshold}; status=ComplianceStatus.PASS if ok else ComplianceStatus.WARNING; why="Governing law is on the illustrative approved list." if ok else "Governing law is outside the illustrative approved list."
        elif r.type=="conditional_required":
            amount,_=_raw(terms,"loan_amount")
            if isinstance(amount,Money): amount=amount.amount
            if amount is None: why="Loan amount is missing, so collateral applicability is unknown."
            elif float(amount)<=r.applies_above: status=ComplianceStatus.PASS; why="Collateral rule does not apply below the threshold."
            else: ok=value not in (None,""); status=ComplianceStatus.PASS if ok else ComplianceStatus.FAIL; why="Collateral is present." if ok else "Collateral is required above the loan threshold and is missing."
        findings.append(ComplianceFinding(rule_id=r.id,rule_name=r.name,policy_version=policy.version,status=status,severity=r.severity,observed_value=value,requirement=r.threshold if r.threshold is not None else r.applies_above,explanation=why,evidence=evidence))
    return findings
