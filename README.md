# ClaimSense Insights

ClaimSense Insights is a Streamlit application for querying an insurance claims dataset with natural language. It uses a LangGraph workflow, a guarded SQL agent, LiteLLM/Groq models, and a read-only SQLite database.

## Features

- Ask claims questions through a chat-style interface.
- Switch between a claims manager and call-centre role.
- Apply role-based access to database tables.
- Inspect every step of the SQL workflow in the UI.
- Block writes, deletes, CTEs, multiple statements, and unauthorized tables.
- Record each request, generated SQL, and outcome in `audit_log.txt`.
- Demonstrate LiteLLM model fallback when the primary model fails.

## Prerequisites

- Python 3.10 or later
- A Groq API key

## Setup

From the project directory:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Create a `.env` file in this directory:

```dotenv
GROQ_API_KEY=your_groq_api_key
```

Alternatively, export the key in the terminal:

```bash
export GROQ_API_KEY=your_groq_api_key
```

Initialize the SQLite database:

```bash
python database.py
```

This recreates `insights.db` from `sample_data.sql`.

## Run the App

```bash
streamlit run app.py
```

Open the local URL shown by Streamlit. Choose a role in the sidebar and enter a question.

Example questions:

- "Top 5 garages by total amount paid this year"
- "Which city has the highest rejection rate for health claims?"
- "What is the total amount we paid out last month?"

## Role Permissions

| Role | Accessible tables |
| --- | --- |
| Claims manager | `policies`, `claims`, `payments` |
| Call centre | `claims` |

The `customers` table contains personal data and is not exposed to either role.

## Workflow

The LangGraph workflow in `workflow.py` runs these steps in order:

1. `load_schema`: Load the schema available to the selected role.
2. `sql_agent`: Use an LLM agent and tools to generate and test SQL.
3. `check_sql`: Validate SQL syntax and role permissions.
4. `run_sql`: Execute a read-only SQLite query.
5. `explain`: Convert query results into a short answer.
6. `format_and_log`: Return the answer and write to `audit_log.txt`.

The agent can use:

- `lookup_term`: Resolve ClaimSense-specific business terminology.
- `try_query`: Test a guarded SQL query against the database.

## Model Configuration

Models are configured in `config.py` through a LiteLLM router:

- `sql-agent`: `groq/openai/gpt-oss-120b`
- `explainer`: `groq/openai/gpt-oss-20b`

The two jobs are configured to fall back to each other if one model fails.

To test fallback directly:

```bash
python fallback_demo.py
```

The demo intentionally gives the primary model a wrong key and shows LiteLLM routing the request to the fallback model.

## LangSmith Tracing

`config.py` sets the LangSmith project name to `claims-insights`. To enable tracing, configure the standard LangSmith environment variables required in your environment, such as:

```dotenv
LANGCHAIN_TRACING_V2=true
LANGCHAIN_API_KEY=your_langsmith_api_key
```

Tracing is not required to run the application.

## Project Structure

```text
app.py            Streamlit interface
workflow.py       LangGraph workflow definition
nodes.py          Workflow step implementations
agent.py          SQL agent construction
tools.py          Glossary and guarded SQL tools
prompts.py        SQL agent and explainer prompts
config.py         LiteLLM/Groq and LangSmith configuration
database.py       SQLite database creation and read-only query helper
sample_data.sql   Database schema and sample records
fallback_demo.py  LiteLLM fallback demonstration
visuals/          Supporting workflow visuals
```

## Safety and Guardrails

Only one SQLite `SELECT` statement is accepted. Generated SQL is checked after generation and also when the agent uses the test-query tool. The final database connection is opened in read-only mode, and table access is limited by the selected role.
