"""Compara rodadas do mesmo cenário feitas com redações diferentes do requisito.

Lê pastas de registro criadas por `cenario_llm.py` e `cenario_ollama.py` e confere cada
modelo aceito com o modelo do artigo (`examples/estufa.node`): o que o modelo declara
(assinatura) e o projeto gerado. Não chama nenhuma LLM.

Uso, a partir da raiz do protótipo:

    python examples/compara_redacoes.py --out runs/<pasta> runs/<rodada 1> runs/<rodada 2> ...
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from cenario_llm import BASELINE, ROOT, diff_paths, dump, signature, write  # noqa: E402
from cenario_ollama import compare_code  # noqa: E402

from iotnode.generate import render  # noqa: E402
from iotnode.validate import check  # noqa: E402


def span(values):
    values = [v for v in values if v is not None]
    if not values:
        return "-"
    low, high = min(values), max(values)
    return f"{low}" if low == high else f"{low} a {high}"


def without_rule_names(sig):
    """A mesma assinatura, com as regras identificadas pelo conteúdo e não pelo nome."""
    rules = {f"{r['actuator']} {r['state']} when {r['sensor']} {r['op']} {r['value']}": True
             for r in sig["rules"].values()}
    return {**sig, "rules": rules}


def load(run_dir, base_sig, base_files):
    summary = json.loads((run_dir / "resumo.json").read_text(encoding="utf8"))
    rows = []
    for path in sorted(run_dir.glob("execucao-*.json")):
        rec = json.loads(path.read_text(encoding="utf8"))
        row = {
            "execucao": rec["execucao"],
            "resultado": rec["resultado"],
            "motivo": rec.get("motivo"),
            "n_tentativas": rec["n_tentativas"],
            "tokens_entrada": rec["tokens_entrada"],
            "tokens_saida": rec["tokens_saida"],
            "duracao_s": rec["duracao_s"],
        }
        if rec["resultado"] == "aceito":
            text = rec["modelo"]
            model, _ = check(text)
            code = compare_code(base_files, render(model, BASELINE.name, text.strip() + "\n"))
            row.update(
                modelo=text,
                sha256=hashlib.sha256(text.encode("utf8")).hexdigest()[:16],
                diferencas_frente_ao_artigo=diff_paths(base_sig, signature(model)),
                diferencas_sem_nomes_de_regra=diff_paths(
                    without_rule_names(base_sig), without_rule_names(signature(model))),
                codigo_frente_ao_artigo=code["resultado"],
            )
        rows.append(row)
    return {
        "pasta": run_dir.name,
        "requisito": summary["requisito"],
        "modelo_llm": summary["modelo_llm"],
        "prompt_caracteres": summary["prompt_caracteres"],
        "execucoes": rows,
    }


def to_markdown(rounds):
    out = [
        "# Comparação entre redações do requisito",
        "",
        f"Referência: o modelo do artigo, `{BASELINE.relative_to(ROOT).as_posix()}`. "
        "A assinatura é o que o modelo declara (nó, tópico, sensores, atuadores, regras e publicação), "
        "sem depender de espaços, comentários ou ordem.",
        "",
        "## Resumo por rodada",
        "",
        "| Requisito | LLM | Prompt (car.) | Aceitas na 1ª tentativa | Textos distintos | Assinatura igual à do artigo "
        "| Igual, salvo nomes de regra | Código igual ao do artigo | Tokens de entrada | Tokens de saída | Duração (s) |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in rounds:
        runs = r["execucoes"]
        ok = [e for e in runs if e["resultado"] == "aceito"]
        first = sum(1 for e in ok if e["n_tentativas"] == 1)
        same_sig = sum(1 for e in ok if not e["diferencas_frente_ao_artigo"])
        same_content = sum(1 for e in ok if not e["diferencas_sem_nomes_de_regra"])
        same_code = sum(1 for e in ok if e["codigo_frente_ao_artigo"] != "difere fora dos comentários")
        out.append(
            f"| `{r['requisito']}` | `{r['modelo_llm']}` | {r['prompt_caracteres']} | {first} de {len(runs)} "
            f"| {len({e['sha256'] for e in ok})} | {same_sig} de {len(runs)} | {same_content} de {len(runs)} "
            f"| {same_code} de {len(runs)} "
            f"| {span([e['tokens_entrada'] for e in runs])} | {span([e['tokens_saida'] for e in runs])} "
            f"| {span([e['duracao_s'] for e in runs])} |"
        )
    out += [
        "",
        "\"Código igual\" conta os projetos idênticos e os que só diferem em comentários.",
        "",
        "## Por execução",
        "",
        "| Rodada | Execução | Resultado | Tentativas | Texto (SHA-256) | Diferenças frente ao artigo | Código gerado |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in rounds:
        for e in r["execucoes"]:
            if e["resultado"] == "aceito":
                diffs = "; ".join(e["diferencas_frente_ao_artigo"]) or "nenhuma"
                out.append(f"| `{r['pasta']}` | {e['execucao']} | aceito | {e['n_tentativas']} | `{e['sha256']}` "
                           f"| {diffs} | {e['codigo_frente_ao_artigo']} |")
            else:
                out.append(f"| `{r['pasta']}` | {e['execucao']} | {e['resultado']} | {e['n_tentativas']} | - "
                           f"| {e['motivo']} | - |")
    texts = {}
    for r in rounds:
        for e in r["execucoes"]:
            if e["resultado"] == "aceito":
                texts.setdefault(e["sha256"], (e["modelo"], []))[1].append(f"{r['pasta']} #{e['execucao']}")
    out += ["", f"## Textos distintos ({len(texts)})", ""]
    for digest, (text, where) in sorted(texts.items(), key=lambda item: -len(item[1][1])):
        out += [f"`{digest}`, em {len(where)} execuções: {', '.join(where)}", "", "```", text.strip(), "```", ""]
    out += [
        "Limites: poucas execuções de um cenário mostram o comportamento neste cenário; não são taxa de acerto. "
        "Tokens e tempos de LLMs diferentes não se comparam um a um.",
        "",
    ]
    return "\n".join(out)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("runs", nargs="+", help="pastas de registro das rodadas")
    parser.add_argument("--out", required=True, help="pasta da comparação")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")

    base_text = BASELINE.read_text(encoding="utf8")
    base_model, _ = check(base_text)
    base_sig = signature(base_model)
    base_files = render(base_model, BASELINE.name, base_text)
    rounds = [load(Path(p), base_sig, base_files) for p in args.runs]

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    dump(out_dir / "comparacao.json", rounds)
    write(out_dir / "COMPARACAO.md", to_markdown(rounds))
    print(to_markdown(rounds))
    return 0


if __name__ == "__main__":
    sys.exit(main())
