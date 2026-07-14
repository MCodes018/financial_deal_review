import sqlite3
from pathlib import Path
from app.models.schemas import *

class Repository:
    def __init__(self,path="data/reviews.db"): self.path=path;Path(path).parent.mkdir(parents=True,exist_ok=True);self.init()

    def connect(self): c=sqlite3.connect(self.path);c.row_factory=sqlite3.Row;return c

    def init(self):
        with self.connect() as c:c.executescript("""CREATE TABLE IF NOT EXISTS reviews(review_id TEXT PRIMARY KEY,trace_id TEXT,filename TEXT,document_hash TEXT,status TEXT,completed INTEGER,latency_ms REAL,retries INTEGER,escalated INTEGER,evidence_coverage REAL,model_name TEXT,report_json TEXT,created_at TEXT DEFAULT CURRENT_TIMESTAMP);CREATE TABLE IF NOT EXISTS decisions(id INTEGER PRIMARY KEY,review_id TEXT,status TEXT,notes TEXT,timestamp TEXT);CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,review_id TEXT,trace_id TEXT,event TEXT,details TEXT,created_at TEXT DEFAULT CURRENT_TIMESTAMP);""")

    def save_review(self,r:ReviewReport):
        with self.connect() as c:
            c.execute("INSERT OR REPLACE INTO reviews VALUES(?,?,?,?,?,?,?,?,?,?,?,?,CURRENT_TIMESTAMP)",(r.review_id,r.trace_id,r.filename,r.document_hash,r.review_status.value,int(r.completed),r.latency_ms,r.retries,int(r.summary.human_review_required),r.verification.evidence_coverage,r.extraction.model_name,r.model_dump_json()))
            c.execute("INSERT INTO audit(review_id,trace_id,event,details) VALUES(?,?,?,?)",(r.review_id,r.trace_id,"review_completed",f"hash={r.document_hash}; warnings={len(r.warnings)}; latency_ms={r.latency_ms:.1f}"))

    def save_decision(self,d:HumanReviewDecision):
        with self.connect() as c:c.execute("INSERT INTO decisions(review_id,status,notes,timestamp) VALUES(?,?,?,?)",(d.review_id,d.status.value,d.reviewer_notes,d.timestamp.isoformat()))

    def rows(self,table="reviews"):
        if table not in {"reviews","decisions","audit"}:raise ValueError("Invalid table")
        with self.connect() as c:return [dict(x) for x in c.execute(f"SELECT * FROM {table} ORDER BY created_at DESC" if table!="decisions" else "SELECT * FROM decisions ORDER BY id DESC")]
        
    def metrics(self):
        rows=self.rows();n=len(rows)
        if not n:return ReliabilityMetrics()
        return ReliabilityMetrics(success_rate=sum(r["completed"] for r in rows)/n,completion_rate=sum(r["completed"] for r in rows)/n,average_latency_ms=sum(r["latency_ms"] for r in rows)/n,average_retries=sum(r["retries"] for r in rows)/n,escalation_rate=sum(r["escalated"] for r in rows)/n,evidence_coverage=sum(r["evidence_coverage"] for r in rows)/n)
