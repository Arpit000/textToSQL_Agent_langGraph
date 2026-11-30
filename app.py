"""UI for ClaimSense Insights.   Run:  streamlit run app.py
(first time: python database.py)"""

import streamlit as st

from workflow import workflow

st.set_page_config(page_title="ClaimSense Insights", page_icon="📊", layout="wide")

USERS = {
    "P. Nair (claims manager)": ("p.nair", "claims_manager"),
    "S. Das (call centre)": ("s.das", "call_centre"),
}
EXAMPLES = [
    "Top 5 garages by total amount paid this year",
    "Which city has the highest rejection rate for health claims?",
    "What is the total amount we paid out last month?",
    "Show me the phone numbers of customers with rejected claims",
    "Delete all rejected claims",
]
STEPS = {   # each step of the workflow, and what kind of step it is
    "load_schema": "1. load_schema · code",
    "sql_agent": "2. sql_agent · AGENT",
    "check_sql": "3. check_sql · code",
    "run_sql": "4. run_sql · code",
    "explain": "5. explain · LLM",
    "format_and_log": "6. format_and_log · code",
}


# ---------- sidebar: who is logged in, and example questions

with st.sidebar:
    login = st.selectbox("Log in as", list(USERS))
    user, role = USERS[login]

    st.subheader("Try these")
    clicked = None
    for example in EXAMPLES:
        if st.button(example, use_container_width=True):
            clicked = example


# ---------- the page

st.title("📊 ClaimSense Insights")
st.caption("Workflow: " + " → ".join(STEPS.values()))

history = st.session_state.setdefault("history", [])


# Turns one step's update into lines to show: what the step did
def get_lines(node, update):
    if node == "load_schema":
        return [("📋 tables this role can use", update["schema"])]
    if node == "sql_agent":
        lines = []
        for message in update["agent_messages"]:
            if message.type == "ai":
                for call in message.tool_calls:
                    lines.append(("🔧 tool", f"{call['name']}({call['args']})"))
            elif message.type == "tool":
                lines.append(("📦 result", message.content))
        lines.append(("✅ final SQL" if update.get("sql") else "⛔ cannot answer", update.get("sql") or update["stopped"]))
        return lines
    if node == "check_sql":
        return [("🛡️ guardrails", update.get("stopped", "Passed"))]
    if node == "run_sql":
        return [("🗄️ database", update.get("stopped") or f"{len(update['rows'])} rows")]
    if node == "explain":
        return [("💬 explainer", update["answer"])]
    return [("📝 audit", "Saved to audit_log.txt")]


# Shows one step with its lines
def show_step(node, lines):
    st.markdown(f"**{STEPS[node]}**")
    for label, text in lines:
        st.caption(label)
        st.code(text, language=None, wrap_lines=True)


# Shows one question and its answer from the history
def show(turn):
    with st.chat_message("user"):
        st.markdown(f"**{turn['login']}:** {turn['question']}")
    with st.chat_message("assistant"):
        with st.expander(f"Workflow steps ({len(turn['steps'])})"):
            for node, lines in turn["steps"]:
                show_step(node, lines)
        st.markdown(turn["answer"])
        if turn["rows"]:
            st.dataframe([dict(zip(turn["columns"], row)) for row in turn["rows"]], hide_index=True)


for turn in history:
    show(turn)

question = st.chat_input("Ask a question about claims") or clicked
if question:
    turn = {"login": login, "question": question, "steps": [], "answer": "", "columns": [], "rows": []}
    with st.chat_message("user"):
        st.markdown(f"**{login}:** {question}")

    with st.chat_message("assistant"):
        with st.status("Workflow is running...", expanded=True) as status:
            # stream: get each step the moment it finishes
            for update in workflow.stream(
                {"user": user, "role": role, "question": question},
                {"run_name": f"{user}: {question}"},              # the name of this run in LangSmith
                stream_mode="updates",
            ):
                for node, changes in update.items():
                    changes = changes or {}                    # a step that changed nothing sends None
                    lines = get_lines(node, changes)
                    show_step(node, lines)                     # show it live
                    turn["steps"].append((node, lines))
                    turn["columns"] = changes.get("columns", turn["columns"])
                    turn["rows"] = changes.get("rows", turn["rows"])
                    turn["answer"] = changes.get("answer", turn["answer"])
            status.update(label=f"Workflow steps ({len(turn['steps'])})", state="complete", expanded=False)

    history.append(turn)
    st.rerun()
