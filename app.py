
import sqlite3
import os

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from dotenv import load_dotenv
from hindsight_client import Hindsight

load_dotenv()

hindsight = Hindsight(
    base_url=os.getenv("HINDSIGHT_BASE_URL"),
    api_key=os.getenv("HINDSIGHT_API_KEY")
)

BANK_ID = "cross-mind"

app = FastAPI(title="CROSS-MIND", version="1.0")


def init_db():
    conn = sqlite3.connect("crossmind.db")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS incidents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            team TEXT NOT NULL,
            problem TEXT NOT NULL,
            root_cause TEXT,
            solution TEXT,
            outcome TEXT
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS team_permissions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            requesting_team TEXT NOT NULL,
            source_team TEXT NOT NULL,
            UNIQUE(requesting_team, source_team)
        )
    """)

    conn.execute("""
        INSERT OR IGNORE INTO team_permissions
        (requesting_team, source_team)
        VALUES ('Data Science Team', 'AI Team')
    """)

    conn.commit()
    conn.close()


init_db()


class Incident(BaseModel):
    team: str
    problem: str
    root_cause: str
    solution: str
    outcome: str


class Permission(BaseModel):
    requesting_team: str
    source_team: str


@app.get("/")
def home():
    return {"message": "Welcome to CROSS-MIND!", "status": "running"}


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.post("/incidents")
def create_incident(incident: Incident):
    conn = sqlite3.connect("crossmind.db")
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO incidents
        (team, problem, root_cause, solution, outcome)
        VALUES (?, ?, ?, ?, ?)
    """, (
        incident.team,
        incident.problem,
        incident.root_cause,
        incident.solution,
        incident.outcome
    ))

    conn.commit()
    new_id = cursor.lastrowid
    conn.close()

    memory_content = (
        f"Team: {incident.team}. "
        f"Problem: {incident.problem}. "
        f"Root cause: {incident.root_cause}. "
        f"Solution: {incident.solution}. "
        f"Outcome: {incident.outcome}."
    )

    try:
        hindsight.retain(
            bank_id=BANK_ID,
            content=memory_content,
            metadata={"team": incident.team},
            tags=[f"team:{incident.team}"]
        )
        memory_status = "stored_in_hindsight"
    except Exception as e:
        memory_status = f"local_only: {str(e)}"

    return {
        "message": "Incident saved successfully",
        "incident_id": new_id,
        "hindsight_status": memory_status
    }


@app.get("/incidents")
def get_incidents():
    conn = sqlite3.connect("crossmind.db")
    conn.row_factory = sqlite3.Row

    rows = conn.execute(
        "SELECT * FROM incidents ORDER BY id DESC"
    ).fetchall()

    result = [dict(row) for row in rows]
    conn.close()

    return result


@app.get("/learn/{team}")
def learn_from_others(team: str):
    conn = sqlite3.connect("crossmind.db")
    conn.row_factory = sqlite3.Row

    allowed_rows = conn.execute("""
        SELECT source_team FROM team_permissions
        WHERE requesting_team = ?
    """, (team,)).fetchall()

    allowed_teams = [row["source_team"] for row in allowed_rows]

    if not allowed_teams:
        conn.close()
        return {
            "requesting_team": team,
            "shared_knowledge": [],
            "hindsight_memories": []
        }

    placeholders = ",".join("?" for _ in allowed_teams)

    rows = conn.execute(
        f"SELECT * FROM incidents WHERE team IN ({placeholders}) ORDER BY id DESC",
        allowed_teams
    ).fetchall()

    shared_knowledge = [dict(row) for row in rows]
    conn.close()

    hindsight_memories = []

    try:
        for source_team in allowed_teams:
            result = hindsight.recall(
                bank_id=BANK_ID,
                query=f"Find lessons, root causes and solutions from {source_team} related to problems faced by {team}.",
                tags=[f"team:{source_team}"],
                max_tokens=2000
            )

            for memory in result.results:
                hindsight_memories.append({
                    "source_team": source_team,
                    "text": memory.text
                })

    except Exception as e:
        raise HTTPException(
            status_code=502,
            detail=f"Hindsight recall failed: {str(e)}"
        )

    return {
        "requesting_team": team,
        "shared_knowledge": shared_knowledge,
        "hindsight_memories": hindsight_memories
    }


@app.post("/permissions")
def grant_permission(permission: Permission):
    conn = sqlite3.connect("crossmind.db")

    conn.execute("""
        INSERT OR IGNORE INTO team_permissions
        (requesting_team, source_team)
        VALUES (?, ?)
    """, (
        permission.requesting_team,
        permission.source_team
    ))

    conn.commit()
    conn.close()

    return {"message": "Permission granted successfully"}
