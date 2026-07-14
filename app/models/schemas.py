from __future__ import annotations
from datetime import date,datetime,timezone
from enum import Enum
from typing import Any,TypedDict
from pydantic import BaseModel,Field
class Severity(str,Enum): LOW="low"; MEDIUM="medium"; HIGH="high"; CRITICAL="critical"
class ComplianceStatus(str,Enum): PASS="PASS"; FAIL="FAIL"; WARNING="WARNING"; UNEVALUABLE="UNEVALUABLE"
class ReviewStatus(str,Enum): NEEDS_REVIEW="needs_review"; APPROVED="approved_for_further_review"; REQUEST_CHANGES="request_changes"
class SourceEvidence(BaseModel):
    page:int|None=Field(None,ge=1); paragraph:int|None=Field(None,ge=1); excerpt:str=Field(min_length=1,max_length=600)
class EvidencedValue(BaseModel): value:Any; evidence:list[SourceEvidence]=Field(min_length=1)
class Money(BaseModel): amount:float=Field(gt=0); currency:str=Field(pattern=r"^[A-Z]{3}$")
class InterestRate(BaseModel): rate_type:str; percent:float|None=Field(None,ge=0,le=100); spread_bps:int|None=Field(None,ge=0,le=10000)
class MoneyValue(BaseModel): value:Money; evidence:list[SourceEvidence]=Field(min_length=1)
class InterestRateValue(BaseModel): value:InterestRate; evidence:list[SourceEvidence]=Field(min_length=1)
class DateValue(BaseModel): value:date; evidence:list[SourceEvidence]=Field(min_length=1)
class RatioValue(BaseModel): value:float=Field(ge=0,le=10); evidence:list[SourceEvidence]=Field(min_length=1)
class DealTerms(BaseModel):
    borrower_name:EvidencedValue|None=None; lender_name:EvidencedValue|None=None; loan_amount:MoneyValue|None=None
    currency:EvidencedValue|None=None; facility_type:EvidencedValue|None=None; loan_purpose:EvidencedValue|None=None
    interest_rate:InterestRateValue|None=None; agreement_date:DateValue|None=None; maturity_date:DateValue|None=None; collateral:EvidencedValue|None=None
    guarantors:EvidencedValue|None=None; governing_law:EvidencedValue|None=None; repayment_frequency:EvidencedValue|None=None
    loan_to_value_ratio:RatioValue|None=None; debt_service_coverage_ratio:RatioValue|None=None
    financial_covenants:EvidencedValue|None=None; reporting_requirements:EvidencedValue|None=None; events_of_default:EvidencedValue|None=None
    missing_fields:list[str]=Field(default_factory=list)
class ExtractionResult(BaseModel): terms:DealTerms; confidence:float=Field(ge=0,le=1); model_name:str
class PolicyRule(BaseModel): id:str; name:str; type:str; field:str; severity:Severity; threshold:Any=None; operator:str|None=None; applies_above:float|None=None
class ComplianceFinding(BaseModel):
    rule_id:str; rule_name:str; policy_version:str; status:ComplianceStatus; severity:Severity; observed_value:Any=None
    requirement:Any=None; explanation:str; evidence:list[SourceEvidence]=Field(default_factory=list)
class RiskFinding(BaseModel):
    category:str; title:str; severity:Severity; confidence:float=Field(ge=0,le=1); explanation:str
    evidence:list[SourceEvidence]=Field(min_length=1); mitigation:str; finding_type:str
class VerificationIssue(BaseModel): code:str; message:str; severity:Severity; retry_node:str|None=None
class VerificationResult(BaseModel):
    verified:bool; evidence_coverage:float=Field(ge=0,le=1); contradiction_count:int=Field(ge=0)
    unsupported_claim_count:int=Field(ge=0); issues:list[VerificationIssue]=Field(default_factory=list)
class ReviewSummary(BaseModel): memorandum:str; human_review_required:bool; escalation_reasons:list[str]=Field(default_factory=list)
class HumanReviewDecision(BaseModel):
    review_id:str; status:ReviewStatus; reviewer_notes:str=Field(max_length=3000); timestamp:datetime=Field(default_factory=lambda:datetime.now(timezone.utc))
class ReliabilityMetrics(BaseModel):
    success_rate:float=0; completion_rate:float=0; average_latency_ms:float=0; average_retries:float=0
    escalation_rate:float=0; evidence_coverage:float=0; extraction_accuracy:float|None=None
    compliance_accuracy:float|None=None; risk_precision:float|None=None; risk_recall:float|None=None
class ReviewReport(BaseModel):
    review_id:str; trace_id:str; filename:str; document_hash:str; extraction:ExtractionResult
    compliance:list[ComplianceFinding]; risks:list[RiskFinding]; verification:VerificationResult; summary:ReviewSummary
    review_status:ReviewStatus; warnings:list[str]=Field(default_factory=list); retries:int=0; latency_ms:float=0; completed:bool=True
class ReviewState(TypedDict,total=False):
    data:bytes; filename:str; review_id:str; trace_id:str; document:Any; extraction:ExtractionResult
    compliance:list[ComplianceFinding]; risks:list[RiskFinding]; verification:VerificationResult; summary:ReviewSummary
    warnings:list[str]; retries:int; llm_failed:bool; node_status:dict[str,str]; node_timings:dict[str,float]; settings:Any
