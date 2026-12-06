"""Roda o cenário requisito -> modelo com uma LLM real e registra tudo em runs/.

Cada execução é uma conversa nova: o prompt de `iotnode.prompt.build_prompt` vai como
única mensagem de usuário e a resposta passa pelo laço `requirement_to_model`
(até 3 tentativas). Quem escreve o modelo é a LLM chamada aqui, não um assistente.

Uso, a partir da raiz do protótipo (a chave fica em API_CLAUDE_KEY ou ANTHROPIC_API_KEY):

    python -m pip install anthropic
    python examples/cenario_llm.py examples/requisito_estufa.txt

Regra de adoção, fixada antes de rodar: vale o modelo aceito da execução 1; se ela
não for aceita, o da primeira execução aceita. As outras execuções servem para
comparar. Cinco execuções de um requisito mostram o comportamento neste cenário;
não são taxa de acerto.
"""
import argparse
import datetime as dt
import difflib
import hashlib
import json
import os
import platform
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import anthropic  # noqa: E402
import jinja2  # noqa: E402
import textx  # noqa: E402

from iotnode.generate import render  # noqa: E402
from iotnode.pipeline import PipelineError, requirement_to_model  # noqa: E402
from iotnode.prompt import build_prompt  # noqa: E402
from iotnode.validate import check, has_errors, period_ms  # noqa: E402

MODEL = "claude-sonnet-5-5"
KEY_VARS = ("API_CLAUDE_KEY", "ANTHROPIC_API_KEY")
BASELINE = ROOT / "examples" / "estufa.node"
CALL_FORM = (
    "API Messages da Anthropic (POST /v1/messages) pelo SDK Python `anthropic`; "
    "uma mensagem de usuário com o prompt inteiro; sem prompt de sistema, sem "
    "ferramentas e sem histórico"
)
NOT_SENT = "system, temperature, top_p, top_k, thinking, effort, fallbacks"


def now():
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def write(path, text):
    path.write_text(text, encoding="utf8", newline="\n")


def dump(path, data):
    write(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


# --- chamada à LLM -----------------------------------------------------------
def make_llm(client, model, max_tokens, attempts):
    """Devolve a função `llm` do pipeline; cada chamada fica registrada em `attempts`."""

    def llm(prompt):
        entry = {"tentativa": len(attempts) + 1, "inicio": now(), "prompt": prompt}
        attempts.append(entry)
        started = time.monotonic()
        # Só os campos obrigatórios: valem os padrões do modelo. Sem `system`, sem
        # temperature/top_p/top_k (o Sonnet 5.5 recusa valores fora do padrão), sem
        # `thinking`, sem `effort` e sem `fallbacks`: a resposta registrada tem de
        # ser deste modelo, não de um substituto.
        message = client.messages.create(
            model=model,
            max_tokens=max_tokens,
            messages=[{"role": "user", "content": prompt}],
        )
        entry["duracao_s"] = round(time.monotonic() - started, 2)
        entry["request_id"] = getattr(message, "_request_id", None)
        entry["mensagem"] = message.to_dict()
        text = "".join(block.text for block in message.content if block.type == "text")
        entry["resposta"] = text
        if message.stop_reason == "refusal":
            raise PipelineError("a LLM recusou o pedido (stop_reason = refusal)")
        if message.stop_reason == "max_tokens":
            raise PipelineError("resposta cortada por max_tokens")
        return text

    return llm


def run_once(index, requirement, client, args):
    """Uma execução completa do laço. Devolve (registro, erro fatal da API ou None)."""
    attempts, log_lines = [], []
    record = {"execucao": index, "inicio": now(), "modelo_llm": args.model}

    def log(line):
        log_lines.append(line)
        print(f"    {line}")

    fatal = None
    try:
        text, _, _ = requirement_to_model(
            requirement,
            make_llm(client, args.model, args.max_tokens, attempts),
            max_attempts=args.max_attempts,
            log=log,
        )
        record.update(resultado="aceito", modelo=text)
    except PipelineError as err:
        record.update(resultado="parou", motivo=str(err))
    except (anthropic.RateLimitError, anthropic.InternalServerError, anthropic.APIConnectionError) as err:
        fatal = f"falha transitória da API ({type(err).__name__}): {err}"
    except anthropic.APIStatusError as err:
        fatal = f"a API recusou a chamada ({err.status_code}, {type(err).__name__}): {err.message}"
    if fatal:
        record.update(resultado="erro_api", motivo=fatal)

    # A validação é determinística: repetir a checagem aqui dá o mesmo resultado do laço.
    for attempt in attempts:
        if "resposta" not in attempt:
            continue
        answer = attempt["resposta"].strip()
        if answer.startswith("FALTA:"):
            attempt["portao"] = None
            continue
        model, issues = check(answer)
        attempt["portao"] = {
            "aceito": model is not None and not has_errors(issues),
            "problemas": [str(issue) for issue in issues],
        }

    usages = [a["mensagem"].get("usage") or {} for a in attempts if "mensagem" in a]
    record["n_tentativas"] = len(attempts)
    record["tokens_entrada"] = sum(
        (u.get("input_tokens") or 0)
        + (u.get("cache_creation_input_tokens") or 0)
        + (u.get("cache_read_input_tokens") or 0)
        for u in usages
    )
    record["tokens_saida"] = sum(u.get("output_tokens") or 0 for u in usages)
    record["duracao_s"] = round(sum(a.get("duracao_s", 0) for a in attempts), 2)
    record["fim"] = now()
    record["log_do_laco"] = log_lines
    record["tentativas"] = attempts
    return record, fatal


# --- comparação dos modelos ---------------------------------------------------
def signature(model):
    """O que o modelo declara, sem depender de espaços, comentários ou ordem."""
    node = model.node
    sensors = {}
    for s in node.sensors:
        item = {"pin": s.pin, "period_ms": period_ms(s.period)}
        if s.__class__.__name__ == "AnalogSensor":
            item.update(
                tipo="analog",
                scale=1.0 if s.scale is None else s.scale,
                offset=0.0 if s.offset is None else s.offset,
                unit=s.unit,
            )
        else:
            item.update(tipo="digital", pull=s.pull)
        sensors[s.name] = item
    return {
        "node": node.name,
        "topic": node.topic,
        "sensors": sensors,
        "actuators": {a.name: {"pin": a.pin, "active": a.active or "high"} for a in node.actuators},
        "rules": {
            r.name: {
                "actuator": r.actuator.name,
                "state": r.state,
                "sensor": r.sensor.name,
                "op": r.op,
                "value": r.value,
            }
            for r in node.rules
        },
        "publish": {
            "sensors": [s.name for s in node.publish.sensors],
            "period_ms": period_ms(node.publish.period),
            "qos": node.publish.qos or 0,
        },
    }


def diff_paths(a, b, path=""):
    """Campos em que duas assinaturas diferem."""
    if isinstance(a, dict) and isinstance(b, dict):
        out = []
        for key in sorted(set(a) | set(b)):
            here = f"{path}.{key}" if path else key
            if key not in a:
                out.append(f"{here}: só no segundo")
            elif key not in b:
                out.append(f"{here}: só no primeiro")
            else:
                out.extend(diff_paths(a[key], b[key], here))
        return out
    return [] if a == b else [f"{path}: {a!r} != {b!r}"]


def model_lines(text):
    """Linhas do modelo sem as vazias e sem as de comentário (a contagem do artigo)."""
    return [line.strip() for line in text.splitlines() if line.strip() and not line.strip().startswith("//")]


def sizes(text, model):
    lines = model_lines(text)
    files = render(model, BASELINE.name, text.strip() + "\n")
    return {
        "modelo_linhas": len(lines),
        "modelo_caracteres": len("\n".join(line for line in text.splitlines()
                                           if line.strip() and not line.strip().startswith("//"))),
        "projeto_arquivos": len(files),
        "projeto_linhas": sum(len(content.splitlines()) for content in files.values()),
        "projeto_caracteres": sum(len(content) for content in files.values()),
    }


def summarize(records, baseline_text, meta):
    accepted = [r for r in records if r["resultado"] == "aceito"]
    details = {}
    for r in accepted:
        model, _ = check(r["modelo"])
        details[r["execucao"]] = {
            "sha256": hashlib.sha256(r["modelo"].encode("utf8")).hexdigest()[:16],
            "assinatura": signature(model),
            "tamanhos": sizes(r["modelo"], model),
        }

    summary = dict(meta)
    summary["execucoes"] = [
        {
            "execucao": r["execucao"],
            "resultado": r["resultado"],
            "motivo": r.get("motivo"),
            "n_tentativas": r["n_tentativas"],
            "tokens_entrada": r["tokens_entrada"],
            "tokens_saida": r["tokens_saida"],
            "duracao_s": r["duracao_s"],
            "modelos_servidos": sorted({a["mensagem"].get("model") for a in r["tentativas"] if "mensagem" in a}),
            "stop_reasons": [a["mensagem"].get("stop_reason") for a in r["tentativas"] if "mensagem" in a],
            **details.get(r["execucao"], {}),
        }
        for r in records
    ]
    summary["aceitas"] = len(accepted)
    summary["aceitas_na_primeira_tentativa"] = sum(1 for r in accepted if r["n_tentativas"] == 1)
    summary["textos_distintos"] = len({d["sha256"] for d in details.values()})
    summary["assinaturas_distintas"] = len({json.dumps(d["assinatura"], sort_keys=True) for d in details.values()})

    if not accepted:
        summary["adotado"] = None
        return summary

    adopted = accepted[0]
    ref = details[adopted["execucao"]]
    summary["adotado"] = {"execucao": adopted["execucao"], "regra": "primeira execução aceita, na ordem"}
    summary["comparacao_com_o_adotado"] = [
        {
            "execucao": r["execucao"],
            "texto_identico": r["modelo"] == adopted["modelo"],
            "diferencas": diff_paths(ref["assinatura"], details[r["execucao"]]["assinatura"]),
        }
        for r in accepted[1:]
    ]

    base_model, base_issues = check(baseline_text)
    base_ok = base_model is not None and not has_errors(base_issues)
    summary["comparacao_com_o_modelo_anterior"] = {
        "arquivo": BASELINE.relative_to(ROOT).as_posix(),
        "mesmas_linhas": model_lines(baseline_text) == model_lines(adopted["modelo"]),
        "diferencas": diff_paths(signature(base_model), ref["assinatura"]) if base_ok else None,
        "tamanhos_do_anterior": sizes(baseline_text, base_model) if base_ok else None,
        "diff": "".join(
            difflib.unified_diff(
                [line + "\n" for line in model_lines(baseline_text)],
                [line + "\n" for line in model_lines(adopted["modelo"])],
                "anterior",
                "adotado",
            )
        ),
    }
    return summary


def to_markdown(summary):
    env = summary["ambiente"]
    out = [
        f"# Cenário com LLM: {summary['requisito']}",
        "",
        f"- Data: {summary['data']}",
        f"- Modelo pedido: `{summary['modelo_llm']}`",
        f"- Forma de chamada: {summary['forma_de_chamada']}",
        f"- Parâmetros enviados: `model`, `max_tokens = {summary['parametros']['max_tokens']}` e `messages`. "
        f"Não enviados, valem os padrões do modelo: {summary['parametros']['nao_enviados']}",
        f"- Laço: até {summary['max_tentativas']} tentativas por execução (`requirement_to_model`)",
        f"- Prompt inicial: {summary['prompt_caracteres']} caracteres (`prompt.txt`)",
        f"- Ambiente: Python {env['python']}, anthropic {env['anthropic']}, textX {env['textX']}, "
        f"Jinja2 {env['Jinja2']}, {env['sistema']}",
        "",
        "## Execuções",
        "",
        "| Execução | Resultado | Tentativas | Tokens de entrada | Tokens de saída | Duração (s) | Modelo servido |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for e in summary["execucoes"]:
        result = e["resultado"] + (f" ({e['motivo']})" if e.get("motivo") else "")
        out.append(
            f"| {e['execucao']} | {result} | {e['n_tentativas']} | {e['tokens_entrada']} | "
            f"{e['tokens_saida']} | {e['duracao_s']} | {', '.join(e['modelos_servidos'])} |"
        )
    total_in = sum(e["tokens_entrada"] for e in summary["execucoes"])
    total_out = sum(e["tokens_saida"] for e in summary["execucoes"])
    out += [
        "",
        f"Aceitas: {summary['aceitas']} de {len(summary['execucoes'])}; "
        f"na primeira tentativa: {summary['aceitas_na_primeira_tentativa']}. "
        f"Tokens somados: {total_in} de entrada e {total_out} de saída.",
        "",
        "A saída inclui os tokens de raciocínio do modelo quando ele os usa (veja `usage` em cada `execucao-N.json`).",
        "",
        "## Comparação entre os modelos aceitos",
        "",
        f"Textos distintos: {summary['textos_distintos']}. Assinaturas distintas: {summary['assinaturas_distintas']}. "
        "A assinatura reúne o que o modelo declara (nomes, pinos, períodos, escala, regras e publicação) "
        "e ignora espaços, comentários e ordem.",
        "",
    ]
    if summary["adotado"] is None:
        out.append("Nenhuma execução foi aceita; nada a adotar.")
        return "\n".join(out) + "\n"

    adopted = summary["adotado"]["execucao"]
    out += [f"Modelo adotado: execução {adopted} ({summary['adotado']['regra']}).", ""]
    for c in summary.get("comparacao_com_o_adotado", []):
        if c["texto_identico"]:
            out.append(f"- Execução {c['execucao']}: texto idêntico ao adotado.")
        elif not c["diferencas"]:
            out.append(f"- Execução {c['execucao']}: mesma assinatura; só muda a escrita (espaços ou comentários).")
        else:
            out.append(f"- Execução {c['execucao']}: difere em " + "; ".join(f"`{d}`" for d in c["diferencas"]) + ".")
    sizes_ = next(e for e in summary["execucoes"] if e["execucao"] == adopted)["tamanhos"]
    out += [
        "",
        f"Tamanhos do adotado: modelo com {sizes_['modelo_linhas']} linhas e {sizes_['modelo_caracteres']} caracteres; "
        f"projeto gerado com {sizes_['projeto_arquivos']} arquivos, {sizes_['projeto_linhas']} linhas e "
        f"{sizes_['projeto_caracteres']} caracteres.",
        "",
        "## Comparação com o modelo anterior",
        "",
    ]
    base = summary["comparacao_com_o_modelo_anterior"]
    if base["mesmas_linhas"]:
        out.append(f"O adotado tem as mesmas linhas de `{base['arquivo']}` (fora comentários e linhas vazias).")
    else:
        if base["diferencas"] is None:
            out.append(f"`{base['arquivo']}` não passa na validação; não há como comparar os campos.")
        elif base["diferencas"]:
            out.append(f"O adotado difere de `{base['arquivo']}` em: "
                       + "; ".join(f"`{d}`" for d in base["diferencas"]) + ".")
        else:
            out.append(f"O adotado declara o mesmo que `{base['arquivo']}`; só muda a escrita.")
        out += ["", "```diff", base["diff"].rstrip("\n"), "```"]
    out += ["", "Cópia do modelo anterior: `modelo-anterior.node`."]
    return "\n".join(out) + "\n"


# --- linha de comando ---------------------------------------------------------
def main(argv=None, client=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("requirement_file")
    parser.add_argument("--runs", type=int, default=5, help="número de execuções (padrão: 5)")
    parser.add_argument("--model", default=MODEL, help=f"ID do modelo na API (padrão: {MODEL})")
    parser.add_argument("--max-attempts", type=int, default=3)
    parser.add_argument("--max-tokens", type=int, default=16000)
    parser.add_argument("--out", help="pasta do registro (padrão: runs/<data>-<modelo>)")
    args = parser.parse_args(argv)

    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")

    if client is None:
        key = next((os.environ[name] for name in KEY_VARS if os.environ.get(name)), None)
        if not key:
            sys.exit(f"defina a chave da API em {' ou '.join(KEY_VARS)}")
        client = anthropic.Anthropic(api_key=key)

    req_path = Path(args.requirement_file)
    requirement = req_path.read_text(encoding="utf8")
    baseline_text = BASELINE.read_text(encoding="utf8")
    prompt = build_prompt(requirement)

    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    out_dir = Path(args.out) if args.out else ROOT / "runs" / f"{stamp}-{args.model}"
    out_dir.mkdir(parents=True, exist_ok=False)
    write(out_dir / "prompt.txt", prompt)
    write(out_dir / "modelo-anterior.node", baseline_text)

    meta = {
        "data": now(),
        "requisito": req_path.as_posix(),
        "modelo_llm": args.model,
        "forma_de_chamada": CALL_FORM,
        "parametros": {"model": args.model, "max_tokens": args.max_tokens, "nao_enviados": NOT_SENT},
        "max_tentativas": args.max_attempts,
        "prompt_caracteres": len(prompt),
        "ambiente": {
            "python": platform.python_version(),
            "sistema": platform.platform(),
            "anthropic": anthropic.__version__,
            "textX": textx.__version__,
            "Jinja2": jinja2.__version__,
        },
    }

    records, fatal = [], None
    for index in range(1, args.runs + 1):
        print(f"execução {index} de {args.runs}")
        record, fatal = run_once(index, requirement, client, args)
        records.append(record)
        dump(out_dir / f"execucao-{index}.json", record)
        if record["resultado"] == "aceito":
            write(out_dir / f"execucao-{index}.node", record["modelo"] + "\n")
        else:
            print(f"    {record['resultado']}: {record['motivo']}")
        if fatal:
            break

    summary = summarize(records, baseline_text, meta)
    dump(out_dir / "resumo.json", summary)
    write(out_dir / "RESUMO.md", to_markdown(summary))
    print(f"registro em {out_dir}")
    if fatal:
        print(f"interrompido: {fatal}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
