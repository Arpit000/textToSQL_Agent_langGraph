"""The workflow: 6 steps in a fixed order. Only step 2 is an agent.

load_schema -> sql_agent -> check_sql -> run_sql -> explain -> format_and_log
"""

from typing import TypedDict

from langgraph.graph import StateGraph, START, END

from nodes import load_schema, sql_agent, check_sql, run_sql, explain, format_and_log


# What travels from step to step
class State(TypedDict, total=False):
    user: str
    role: str
    question: str
    schema: str            # the tables this role may use
    agent_messages: list   # everything the agent did (for the UI)
    sql: str
    columns: list
    rows: list
    stopped: str           # why the workflow stopped early
    answer: str


# After steps 2, 3 and 4: go on, or jump to the end if something stopped it
def go_on_or_stop(state):
    return "stop" if state.get("stopped") else "go on"


graph = StateGraph(State)
graph.add_node(load_schema)
graph.add_node(sql_agent)
graph.add_node(check_sql)
graph.add_node(run_sql)
graph.add_node(explain)
graph.add_node(format_and_log)

graph.add_edge(START, "load_schema")
graph.add_edge("load_schema", "sql_agent")
graph.add_conditional_edges("sql_agent", go_on_or_stop, {"go on": "check_sql", "stop": "format_and_log"})
graph.add_conditional_edges("check_sql", go_on_or_stop, {"go on": "run_sql", "stop": "format_and_log"})
graph.add_conditional_edges("run_sql", go_on_or_stop, {"go on": "explain", "stop": "format_and_log"})
graph.add_edge("explain", "format_and_log")
graph.add_edge("format_and_log", END)

workflow = graph.compile()
