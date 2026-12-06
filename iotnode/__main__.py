"""Linha de comando: python -m iotnode {check|gen|prompt} ..."""
import argparse
import sys
from pathlib import Path

from .generate import render, write_project
from .prompt import build_prompt
from .validate import check, has_errors


def main(argv=None):
    parser = argparse.ArgumentParser(prog="iotnode")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_check = sub.add_parser("check", help="valida um modelo")
    p_check.add_argument("model")
    p_gen = sub.add_parser("gen", help="valida e gera o projeto ESP-IDF")
    p_gen.add_argument("model")
    p_gen.add_argument("-o", "--out", required=True)
    p_prompt = sub.add_parser("prompt", help="imprime o prompt para um requisito")
    p_prompt.add_argument("requirement_file")
    args = parser.parse_args(argv)

    if args.cmd == "prompt":
        print(build_prompt(Path(args.requirement_file).read_text(encoding="utf8")))
        return 0

    path = Path(args.model)
    text = path.read_text(encoding="utf8")
    model, issues = check(text)
    for issue in issues:
        print(f"{path.name}: {issue}")
    if model is None or has_errors(issues):
        print(f"{path.name}: REJEITADO")
        return 1
    print(f"{path.name}: ACEITO")
    if args.cmd == "gen":
        for rel in write_project(render(model, path.name, text), args.out):
            print(f"  gerado {args.out}/{rel}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
