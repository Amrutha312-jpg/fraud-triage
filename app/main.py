import json, os, sqlite3
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .scoring import score

app = FastAPI(title="FraudTriage")
PAGE = Path(__file__).parent.parent / "static" / "index.html"

def query(sql, args=()):
    with closing(sqlite3.connect(os.getenv("DB_PATH", "fraud.db"))) as con, con:
        con.row_factory = sqlite3.Row
        con.execute("""CREATE TABLE IF NOT EXISTS txn(
            id INTEGER PRIMARY KEY, customer TEXT, amount REAL, city TEXT,
            ts TEXT, score INTEGER, decision TEXT, reasons TEXT, verdict TEXT)""")
        con.execute("CREATE INDEX IF NOT EXISTS idx_cust ON txn(customer, ts)")
        cur = con.execute(sql, args)
        return [dict(r) for r in cur.fetchall()], cur.lastrowid

class Txn(BaseModel):
    customer: str = Field(min_length=1, max_length=40)
    amount: float = Field(gt=0, le=10_000_000)
    city: str = Field(min_length=1, max_length=40)
    timestamp: datetime

class Review(BaseModel):
    verdict: Literal["fraud", "legit"]

@app.get("/")
def home():
    return FileResponse(PAGE)

@app.post("/api/transactions", status_code=201)
def create(t: Txn):
    customer, city = t.customer.strip().upper(), t.city.strip().title()
    ts = t.timestamp.replace(tzinfo=None)
    # Only trusted past payments build the customer's profile
    past, _ = query("""SELECT amount, city FROM txn WHERE customer=? AND ts<=?
        AND (verdict='legit' OR (verdict IS NULL AND decision='APPROVE'))""",
        (customer, ts.isoformat()))
    # Every attempt counts for speed checks, including blocked ones
    recent, _ = query("SELECT id FROM txn WHERE customer=? AND ts BETWEEN ? AND ?",
        (customer, (ts - timedelta(hours=1)).isoformat(), ts.isoformat()))
    ratio = t.amount / (sum(p["amount"] for p in past) / len(past)) if past else 1.0
    new_city = bool(past) and city not in {p["city"] for p in past}
    points, decision, reasons = score(ratio, len(recent), new_city, ts.hour < 5)
    _, new_id = query("""INSERT INTO txn(customer,amount,city,ts,score,decision,reasons)
        VALUES(?,?,?,?,?,?,?)""", (customer, t.amount, city, ts.isoformat(),
        points, decision, json.dumps(reasons)))
    return {"id": new_id, "score": points, "decision": decision, "reasons": reasons}

@app.get("/api/transactions")
def history(decision: Literal["APPROVE", "REVIEW", "BLOCK"] | None = None):
    rows, _ = query("SELECT * FROM txn WHERE (? IS NULL OR decision=?) ORDER BY id DESC LIMIT 100",
                    (decision, decision))
    return [{**r, "reasons": json.loads(r["reasons"])} for r in rows]

@app.patch("/api/transactions/{txn_id}")
def review(txn_id: int, body: Review):
    if not query("SELECT id FROM txn WHERE id=?", (txn_id,))[0]:
        raise HTTPException(404, "Transaction not found")
    query("UPDATE txn SET verdict=? WHERE id=?", (body.verdict, txn_id))
    return {"id": txn_id, "verdict": body.verdict}
