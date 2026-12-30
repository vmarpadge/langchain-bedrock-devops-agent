# LangChain + Bedrock DevOps Agent (sample)

A small, **read-only** DevOps assistant: ask a question, it gathers
evidence with tools (service health, logs, cost estimate, runbooks)
and summarises it — with Amazon Bedrock via LangChain when you have
AWS credentials, or a deterministic offline mock when you don't.

Built as a learning/portfolio sample. Tools return sample data;
swap them for boto3 calls (CloudWatch, ECS/EKS, Cost Explorer) to
make it real. The agent never mutates infrastructure — restart /
scale / rollback / IAM changes are behind an approval gate
(`requires_approval` in `src/devops_agent/tools.py`).

## Quick start (offline, no AWS, no installs)

```bash
cd langchain-bedrock-devops-agent
PYTHONPATH=src python3 -m devops_agent "why is the api slow?"
PYTHONPATH=src python3 -m devops_agent "cost of 10 instances?"
PYTHONPATH=src python3 -m devops_agent "show worker logs"
```

## Run the tests

```bash
python3 -m unittest discover -s tests -v
```

No third-party packages needed — core logic is pure Python and the
LangChain/Bedrock imports are lazy.

## Use real Bedrock

```bash
pip install -r requirements.txt
cp .env.example .env   # set AWS_REGION / BEDROCK_MODEL_ID
aws configure          # or export AWS_PROFILE / SSO login
PYTHONPATH=src python3 -m devops_agent "why is the api slow?" --bedrock
```

Requirements: an AWS account with Bedrock model access enabled in
your region and `bedrock:InvokeModel` permission. Default model:
`anthropic.claude-3-5-sonnet-20241022-v2:0` (override with
`BEDROCK_MODEL_ID`).

## Use as a LangChain tool-calling agent

`build_langchain_agent()` in `src/devops_agent/agent.py` wraps the
same read-only tools with LangChain's `create_agent` +
`ChatBedrockConverse`, so the model chooses tools itself:

```python
from devops_agent.agent import build_langchain_agent
agent = build_langchain_agent()
print(agent.invoke({"messages": [{"role": "user",
      "content": "Is the api healthy? Check logs too."}]}))
```

## Project layout

```
src/devops_agent/
  tools.py     read-only tools (health, logs, cost, runbooks, approval gate)
  agent.py     intent routing, evidence gathering, mock + Bedrock summarise,
               optional LangChain tool-calling agent
  __main__.py  CLI
tests/         unittest suite (offline)
examples/      sample questions
.kiro/steering/  Kiro steering file describing the project conventions
```

## Ideas to extend

- Replace sample data with boto3: CloudWatch metrics/logs, ECS
  service status, Cost Explorer.
- Add a Slack/Teams front end and an approval workflow for actions.
- Add RAG over your runbooks (Bedrock Knowledge Bases) so
  `suggest_runbook` retrieves real docs.
- Guardrails: Bedrock Guardrails + an allow-list of read-only APIs.
