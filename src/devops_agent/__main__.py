"""CLI: python -m devops_agent "why is the api slow?" [--bedrock]"""
import argparse
import sys

from .agent import ask


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Read-only DevOps agent (LangChain + Bedrock)")
    parser.add_argument("question", help="e.g. 'why is the api slow?'")
    parser.add_argument("--bedrock", action="store_true",
                        help="summarise with Amazon Bedrock (needs AWS credentials); "
                             "default is offline mock mode")
    args = parser.parse_args(argv)
    try:
        result = ask(args.question, use_bedrock=args.bedrock)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(result.answer)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
