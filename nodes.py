"""The 6 steps of the workflow. Each step gets the state and returns only what it changed.

    1. load_schema     code    the role decides which tables the agent hears about
    2. sql_agent       AGENT   looks up words, looks at the data, tests its query, hands over the final SQL
    3. check_sql       code    the final query is checked again: the agent is never trusted
    4. run_sql         code    the official run, read-only
    5. explain         LLM     one plain call: rows -> a short answer
    6. format_and_log  code    the reply, and an audit row (who asked what, which SQL ran)

A step that cannot go on sets state["stopped"] to the reason, and the workflow jumps to step 6.
"""

from datetime import datetime
from pathlib import Path

import database
from agent import build_agent
from config import explainer_llm
from prompts import EXPLAINER
from tools import ROLE_TABLES, check_guardrails

LOG = Path(__file__).parent / "audit_log.txt"     # the audit log sits next to the code


# 1. CODE
def load_schema(state):
    tables = ROLE_TABLES[state["role"]]
    return {"schema": "\n\n".join(database.SCHEMA[table] for table in tables)}


# 2. AGENT
def sql_agent(state):
    agent = build_agent(state["schema"])
    result = agent.invoke({"messages": [("user", state["question"])]}, context={"role": state["role"]})
    reply = result["messages"][-1].content.replace("```sql", "").replace("```", "").strip()

    if reply.startswith("CANNOT"):
        return {"stopped": reply.removeprefix("CANNOT:").strip(), "agent_messages": result["messages"]}
    return {"sql": reply, "agent_messages": result["messages"]}


# 3. CODE
def check_sql(state):
    refusal = check_guardrails(state["sql"], state["role"])
    if refusal:
        return {"stopped": refusal}     # not allowed: jump to the last step
    return {}                           # allowed: nothing changes, go on


# 4. CODE
def run_sql(state):
    try:
        columns, rows = database.run_query(state["sql"], limit=100)
    except Exception as error:
        return {"stopped": f"The query failed: {error}"}
    return {"columns": columns, "rows": rows}


# 5. LLM
def explain(state):
    rows = "\n".join([" | ".join(state["columns"])] + [" | ".join(map(str, row)) for row in state["rows"][:30]])
    reply = explainer_llm.invoke(EXPLAINER.format(question=state["question"], rows=rows))
    return {"answer": reply.content}


# 6. CODE
def format_and_log(state):
    # The reply: the answer, or why we stopped
    if state.get("stopped"):
        answer = "I could not answer this. " + state["stopped"]
        outcome = "stopped"
    else:
        answer = state["answer"]
        outcome = "answered"

    # The audit log: who asked what, which SQL ran, and how it ended
    with open(LOG, "a", encoding="utf-8") as file:
        file.write(f"{datetime.now():%Y-%m-%d %H:%M}  {state['user']} ({state['role']}): {state['question']}\n")
        file.write(f"SQL: {state.get('sql', '-')}\n")
        file.write(f"Result: {outcome}\n\n")

    return {"answer": answer}
