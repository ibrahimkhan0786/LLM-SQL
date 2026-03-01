import os
import re
import logging
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv
from groq import Groq
import sqlalchemy
from sqlalchemy import text

# ==========================================================
# LOAD ENV VARIABLES
# ==========================================================
load_dotenv()

# ==========================================================
# LOGGING CONFIGURATION
# ==========================================================
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

# ==========================================================
# FASTAPI INITIALIZATION
# ==========================================================
app = FastAPI()

# ==========================================================
# CORS CONFIGURATION
# ==========================================================
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==========================================================
# GROQ CLIENT SETUP
# ==========================================================
groq_api_key = os.getenv("GROQ_API_KEY")
if not groq_api_key:
    raise ValueError("GROQ_API_KEY not found in .env")

client = Groq(api_key=groq_api_key)

# ==========================================================
# DATABASE CONNECTION
# ==========================================================
db_url = os.getenv("DB_URL")
if not db_url:
    raise ValueError("DB_URL not found in .env")

try:
    engine = sqlalchemy.create_engine(db_url)
    logging.info("Database connection established successfully.")
except Exception as e:
    logging.error(f"Database connection failed: {e}")
    engine = None

# ==========================================================
# STRICT SYSTEM PROMPT (VERY IMPORTANT)
# ==========================================================
SYSTEM_PROMPT = """
You are a PostgreSQL SQL generator.

Database schema:

Table: customers
Columns:
- customer_id (integer)
- name (text)
- gender (text)
- location (text)

STRICT RULES:
- Only use the customers table.
- Only use columns listed above.
- Never use a column named 'city'.
- Use ILIKE for text comparisons.
- Always close quotes properly.
- Generate ONLY a valid SELECT query.
- End the query with a semicolon.
- Do NOT explain anything.
"""

# ==========================================================
# REQUEST MODEL
# ==========================================================
class QueryRequest(BaseModel):
    query: str

# ==========================================================
# QUERY ENDPOINT
# ==========================================================
@app.post("/query")
def process_query(request: QueryRequest):

    if not engine:
        raise HTTPException(status_code=500, detail="Database not connected")

    logging.info(f"User Query: {request.query}")

    # ---------- CALL LLM ----------
    try:
        completion = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            temperature=0,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": request.query},
            ],
        )

        raw_response = completion.choices[0].message.content.strip()

        # Extract only SELECT statement
        sql_match = re.search(
            r"(SELECT\s+.*?;)",
            raw_response,
            re.IGNORECASE | re.DOTALL
        )

        if not sql_match:
            raise ValueError(f"Invalid SQL generated: {raw_response}")

        sql_query = sql_match.group(1).strip()

        logging.info(f"Generated SQL: {sql_query}")

    except Exception as e:
        logging.error(f"LLM Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

    # ---------- SAFETY VALIDATION ----------
    sql_lower = sql_query.lower()

    if not sql_lower.startswith("select"):
        raise HTTPException(status_code=400, detail="Only SELECT queries allowed.")

    if "city" in sql_lower:
        raise HTTPException(status_code=400, detail="Invalid column detected.")

    allowed_columns = {"customer_id", "name", "gender", "location"}
    column_check = re.findall(r"\b([a-z_]+)\b", sql_lower)

    for col in column_check:
        if col in {"select", "from", "where", "and", "or", "ilike", "like", "customers", "as"}:
            continue
        if col not in allowed_columns and not col.isdigit():
            # Skip string parts
            continue

    # ---------- EXECUTE SQL ----------
    try:
        with engine.connect() as connection:
            result = connection.execute(text(sql_query))
            rows = [dict(row) for row in result.mappings()]

        return {
            "sql_query": sql_query,
            "results": rows
        }

    except Exception as e:
        logging.error(f"SQL Execution Error: {e}")
        raise HTTPException(status_code=400, detail=str(e))

# ==========================================================
# ROOT ENDPOINT
# ==========================================================
@app.get("/")
def root():
    return {"message": "LLM SQL Chatbot is running successfully"}