# Project steering (Kiro)

- Read-only DevOps agent: tools may investigate and recommend,
  never mutate infrastructure. Mutating actions must go through
  the approval gate in `src/devops_agent/tools.py`.
- Core logic stays dependency-free; LangChain/Bedrock imports are
  lazy so tests run offline with `python3 -m unittest discover -s tests`.
- Every new tool needs a unit test and deterministic sample data.
- Cite evidence in answers; do not invent metrics.
