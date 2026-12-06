"""Roda o cenário requisito -> modelo com uma LLM local servida pelo Ollama e registra em runs/.

É o mesmo experimento de `cenario_llm.py` com outra LLM: mesmo prompt, mesmo laço
`requirement_to_model`, uma conversa nova por execução, sem prompt de sistema. Serve
para comparar. Não troca o modelo adotado no artigo (`examples/estufa.node`).

Uso, a partir da raiz do protótipo, com o Ollama no ar e o modelo já baixado:

    python examples/cenario_ollama.py examples/requisito_estufa.txt

Vão só `model`, `messages`, `stream = false` e duas opções de infraestrutura: `num_ctx`
(o contexto padrão do Ollama nesta máquina, 4096 tokens, não comporta o prompt mais o
raciocínio) e `num_predict` (teto de saída, igual ao `max_tokens` da rodada pela API).
Amostragem, semente e raciocínio ficam no padrão do modelo. Cinco execuções de um
requisito mostram o comportamento neste cenário; não são taxa de acerto.
"""
import argparse
import ctypes
import datetime as dt
import difflib
import hashlib
import json
import platform
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

# Reaproveita os auxiliares do cenário pela API (assinatura, tamanhos, escrita dos
# arquivos). O import também põe a raiz do protótipo no caminho de módulos.
from cenario_llm import BASELINE, ROOT, diff_paths, dump, model_lines, now, signature, sizes, write

import jinja2  # noqa: E402
import textx  # noqa: E402

from iotnode.generate import render  # noqa: E402
from iotnode.pipeline import PipelineError, requirement_to_model  # noqa: E402
from iotnode.prompt import build_prompt  # noqa: E402
from iotnode.validate import check, has_errors  # noqa: E402

MODEL = "qwen3.5:35b-a3b"
HOST = "http://127.0.0.1:11434"
NEUTRAL = "Responda apenas com a palavra: ok"
CALL_FORM = (
    "API nativa do Ollama (POST /api/chat) pela biblioteca padrão do Python (`urllib`); "
    "uma mensagem de usuário com o prompt inteiro; sem prompt de sistema, sem "
    "ferramentas e sem histórico"
)
NOT_SENT = "system, think, temperature, top_p, top_k, presence_penalty, seed, format, keep_alive"
SERVER_ERRORS = (urllib.error.URLError, TimeoutError, ConnectionError, json.JSONDecodeError)

# O servidor é local: ignora proxies configurados no sistema.
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def call(host, path, payload=None, timeout=60):
    data = None if payload is None else json.dumps(payload).encode("utf8")
    request = urllib.request.Request(
        host.rstrip("/") + path, data=data, headers={"Content-Type": "application/json"}
    )
    with OPENER.open(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf8"))


def request_body(args, prompt):
    return {
        "model": args.model,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
        "options": {"num_ctx": args.num_ctx, "num_predict": args.num_predict},
    }


# --- chamada à LLM -----------------------------------------------------------
def make_llm(args, attempts):
    """Devolve a função `llm` do pipeline; cada chamada fica registrada em `attempts`."""

    def llm(prompt):
        entry = {"tentativa": len(attempts) + 1, "inicio": now(), "prompt": prompt}
        attempts.append(entry)
        started = time.monotonic()
        answer = call(args.host, "/api/chat", request_body(args, prompt), args.timeout)
        entry["duracao_s"] = round(time.monotonic() - started, 2)
        entry["mensagem"] = answer
        message = answer.get("message") or {}
        # O Ollama separa o raciocínio (`thinking`) da resposta (`content`). Só a
        # resposta segue para a validação, como os blocos de texto na rodada pela API.
        text = message.get("content") or ""
        entry["resposta"] = text
        entry["raciocinio_caracteres"] = len(message.get("thinking") or "")
        if answer.get("done_reason") == "length":
            raise PipelineError("resposta cortada por num_predict")
        used = (answer.get("prompt_eval_count") or 0) + (answer.get("eval_count") or 0)
        if used >= args.num_ctx:
            raise PipelineError(f"contexto esgotado ({used} tokens para num_ctx = {args.num_ctx})")
        return text

    return llm


def run_once(index, requirement, args):
    """Uma execução completa do laço. Devolve (registro, erro fatal do servidor ou None)."""
    attempts, log_lines = [], []
    record = {"execucao": index, "inicio": now(), "modelo_llm": args.model}

    def log(line):
        log_lines.append(line)
        print(f"    {line}")

    fatal = None
    try:
        text, _, _ = requirement_to_model(
            requirement, make_llm(args, attempts), max_attempts=args.max_attempts, log=log
        )
        record.update(resultado="aceito", modelo=text)
    except PipelineError as err:
        record.update(resultado="parou", motivo=str(err))
    except SERVER_ERRORS as err:
        fatal = f"falha na chamada ao Ollama ({type(err).__name__}): {err}"
        record.update(resultado="erro_servidor", motivo=fatal)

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

    answers = [a["mensagem"] for a in attempts if "mensagem" in a]
    eval_ns = sum(m.get("eval_duration") or 0 for m in answers)
    record["n_tentativas"] = len(attempts)
    # `prompt_eval_count` já inclui os tokens reaproveitados do cache do servidor.
    record["tokens_entrada"] = sum(m.get("prompt_eval_count") or 0 for m in answers)
    record["tokens_entrada_em_cache"] = sum(m.get("prompt_eval_cached_count") or 0 for m in answers)
    record["tokens_saida"] = sum(m.get("eval_count") or 0 for m in answers)
    record["raciocinio_caracteres"] = sum(a.get("raciocinio_caracteres", 0) for a in attempts)
    record["resposta_caracteres"] = sum(len(a.get("resposta", "")) for a in attempts)
    record["duracao_s"] = round(sum(a.get("duracao_s", 0) for a in attempts), 2)
    record["carga_do_modelo_s"] = round(sum(m.get("load_duration") or 0 for m in answers) / 1e9, 2)
    record["tokens_por_segundo"] = round(record["tokens_saida"] / (eval_ns / 1e9), 1) if eval_ns else None
    record["fim"] = now()
    record["log_do_laco"] = log_lines
    record["tentativas"] = attempts
    return record, fatal


# --- ambiente -----------------------------------------------------------------
def ram_gb():
    if platform.system() != "Windows":
        return None

    class Status(ctypes.Structure):
        _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
            (name, ctypes.c_ulonglong)
            for name in ("total", "avail", "page_total", "page_avail", "virt_total", "virt_avail", "ext")
        ]

    status = Status()
    status.length = ctypes.sizeof(Status)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        return None
    return round(status.total / 2**30, 1)


def gpu():
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
            capture_output=True, text=True, timeout=20, check=True,
        ).stdout.strip()
        return out or None
    except (OSError, subprocess.SubprocessError):
        return None


def loaded_model(host, name):
    """O que o servidor diz do modelo carregado: contexto, memória e fração na GPU."""
    for item in call(host, "/api/ps").get("models", []):
        if name in (item.get("name"), item.get("model")):
            return item
    return None


# --- comparação ---------------------------------------------------------------
def strip_comments(rel, content):
    if rel.endswith(".c"):
        return re.sub(r"/\*.*?\*/", "", content, flags=re.S)
    return "\n".join(line for line in content.splitlines() if not line.lstrip().startswith("#"))


def compare_code(base_files, files):
    """Projeto gerado de um modelo frente ao projeto gerado do modelo do artigo."""
    changed = {}
    for rel in sorted(set(base_files) | set(files)):
        a, b = base_files.get(rel, ""), files.get(rel, "")
        if a != b:
            changed[rel] = list(difflib.unified_diff(
                a.splitlines(), b.splitlines(), f"artigo/{rel}", f"execucao/{rel}", n=0, lineterm=""
            ))
    if not changed:
        status = "idêntico"
    elif all(strip_comments(r, base_files.get(r, "")) == strip_comments(r, files.get(r, "")) for r in changed):
        status = "igual, salvo comentários"
    else:
        status = "difere fora dos comentários"
    return {
        "resultado": status,
        "arquivos_identicos": sorted(set(base_files) & set(files) - set(changed)),
        "diffs": changed,
    }


def file_hashes(files):
    return {rel: hashlib.sha256(content.encode("utf8")).hexdigest() for rel, content in sorted(files.items())}


def summarize(records, baseline_text, meta):
    base_model, base_issues = check(baseline_text)
    base_ok = base_model is not None and not has_errors(base_issues)
    base_sig = signature(base_model) if base_ok else None
    base_files = render(base_model, BASELINE.name, baseline_text) if base_ok else None

    accepted = [r for r in records if r["resultado"] == "aceito"]
    details = {}
    for r in accepted:
        model, _ = check(r["modelo"])
        source = r["modelo"].strip() + "\n"   # o conteúdo de execucao-N.node
        files = render(model, BASELINE.name, source)
        details[r["execucao"]] = {
            "sha256": hashlib.sha256(r["modelo"].encode("utf8")).hexdigest()[:16],
            "assinatura": signature(model),
            "tamanhos": sizes(r["modelo"], model),
            "frente_ao_modelo_do_artigo": {
                "mesmas_linhas": model_lines(baseline_text) == model_lines(r["modelo"]),
                "diferencas": diff_paths(base_sig, signature(model)),
                "codigo_gerado": compare_code(base_files, files),
            } if base_ok else None,
            "arquivos_gerados_sha256": file_hashes(files),
            "duas_geracoes_identicas": files == render(model, BASELINE.name, source),
        }

    summary = dict(meta)
    summary["execucoes"] = [
        {
            "execucao": r["execucao"],
            "resultado": r["resultado"],
            "motivo": r.get("motivo"),
            "n_tentativas": r["n_tentativas"],
            "tokens_entrada": r["tokens_entrada"],
            "tokens_entrada_em_cache": r["tokens_entrada_em_cache"],
            "tokens_saida": r["tokens_saida"],
            "raciocinio_caracteres": r["raciocinio_caracteres"],
            "resposta_caracteres": r["resposta_caracteres"],
            "duracao_s": r["duracao_s"],
            "carga_do_modelo_s": r["carga_do_modelo_s"],
            "tokens_por_segundo": r["tokens_por_segundo"],
            "modelos_servidos": sorted({a["mensagem"].get("model") for a in r["tentativas"] if "mensagem" in a}),
            "done_reasons": [a["mensagem"].get("done_reason") for a in r["tentativas"] if "mensagem" in a],
            **details.get(r["execucao"], {}),
        }
        for r in records
    ]
    summary["aceitas"] = len(accepted)
    summary["aceitas_na_primeira_tentativa"] = sum(1 for r in accepted if r["n_tentativas"] == 1)
    summary["textos_distintos"] = len({d["sha256"] for d in details.values()})
    summary["assinaturas_distintas"] = len({json.dumps(d["assinatura"], sort_keys=True) for d in details.values()})
    summary["modelo_do_artigo"] = {
        "arquivo": BASELINE.relative_to(ROOT).as_posix(),
        "passa_no_portao": base_ok,
        "tamanhos": sizes(baseline_text, base_model) if base_ok else None,
        "arquivos_gerados_sha256": file_hashes(base_files) if base_ok else None,
    }
    if not accepted:
        summary["referencia_da_rodada"] = None
        return summary

    first = accepted[0]
    ref = details[first["execucao"]]
    summary["referencia_da_rodada"] = {"execucao": first["execucao"], "regra": "primeira execução aceita, na ordem"}
    summary["comparacao_com_a_referencia_da_rodada"] = [
        {
            "execucao": r["execucao"],
            "texto_identico": r["modelo"] == first["modelo"],
            "diferencas": diff_paths(ref["assinatura"], details[r["execucao"]]["assinatura"]),
        }
        for r in accepted[1:]
    ]
    return summary


def code_report(summary):
    base = summary["modelo_do_artigo"]
    out = [
        "Comparação do código gerado a partir dos modelos desta rodada",
        f"Data: {now()}",
        f"LLM: {summary['modelo_llm']}",
        "",
        f"Referência: {base['arquivo']} (modelo adotado no artigo)",
        "Cada modelo aceito foi renderizado com o nome de origem estufa.node, como faz",
        "`python -m iotnode gen` sobre uma cópia chamada estufa.node.",
        "",
        "Arquivos gerados da referência (SHA-256):",
    ]
    out += [f"  {digest} *{rel}" for rel, digest in (base["arquivos_gerados_sha256"] or {}).items()]
    by_text = {}
    for e in summary["execucoes"]:
        if e["resultado"] == "aceito":
            by_text.setdefault(e["sha256"], []).append(e)
    for digest, group in by_text.items():
        e = group[0]
        runs = ", ".join(str(g["execucao"]) for g in group)
        out += ["", f"Texto {digest} (execuções: {runs})", "  arquivos gerados (SHA-256):"]
        out += [f"    {h} *{rel}" for rel, h in e["arquivos_gerados_sha256"].items()]
        out.append("  duas gerações do mesmo texto: " + ("idênticas" if e["duas_geracoes_identicas"] else "DIFERENTES"))
        code = (e["frente_ao_modelo_do_artigo"] or {}).get("codigo_gerado")
        if code is None:
            out.append("  a referência não passa na validação; não há como comparar")
            continue
        out += [f"  idêntico à referência: {rel}" for rel in code["arquivos_identicos"]]
        for rel, diff in code["diffs"].items():
            out.append(f"  diff de {rel} (- referência, + esta execução):")
            out += [f"    {line}" for line in diff]
        out.append(f"  resultado frente à referência: {code['resultado']}")
    if not by_text:
        out += ["", "Nenhuma execução foi aceita; não há código gerado para comparar."]
    return "\n".join(out) + "\n"


# --- relatórios ---------------------------------------------------------------
def span(values, unit=""):
    values = [v for v in values if v is not None]
    if not values:
        return "—"
    low, high = min(values), max(values)
    return f"{low}{unit}" if low == high else f"{low} a {high}{unit}"


def describe_vs_article(e):
    vs = e.get("frente_ao_modelo_do_artigo")
    if vs is None:
        return "sem comparação"
    code = vs["codigo_gerado"]["resultado"]
    if vs["mesmas_linhas"]:
        return f"mesmas linhas do modelo do artigo; código gerado {code}"
    if not vs["diferencas"]:
        return f"declara o mesmo que o modelo do artigo, só muda a escrita; código gerado {code}"
    return "difere em " + "; ".join(f"`{d}`" for d in vs["diferencas"]) + f". Código gerado: {code}"


def to_markdown(summary):
    env, srv, par = summary["ambiente"], summary["servidor"], summary["parametros"]
    det = srv["detalhes"]
    loaded = srv.get("carregado") or {}
    size, vram = loaded.get("size") or 0, loaded.get("size_vram") or 0
    out = [
        f"# Cenário com LLM local: {summary['requisito']}",
        "",
        f"- Data: {summary['data']}",
        f"- Modelo pedido: `{summary['modelo_llm']}` (família {det.get('family')}, {det.get('parameter_size')} "
        f"parâmetros, quantização {det.get('quantization_level')}, formato {det.get('format')}, "
        f"digest `{(srv.get('digest') or '')[:12]}`)",
        f"- Servidor: Ollama {srv['versao']} em `{srv['host']}`, na própria máquina. Modelo carregado com "
        f"contexto de {loaded.get('context_length')} tokens; {size / 1e9:.1f} GB carregados, "
        f"{vram / 1e9:.1f} GB na GPU ({(100 * vram / size if size else 0):.0f}%) e o resto na CPU",
        f"- Hardware: GPU {env['gpu']}; CPU {env['cpu']}; {env['ram_gb']} GB de RAM",
        f"- Forma de chamada: {summary['forma_de_chamada']}",
        f"- Parâmetros enviados: `model`, `messages`, `stream = false`, `options.num_ctx = {par['num_ctx']}` e "
        f"`options.num_predict = {par['num_predict']}`. Não enviados, valem os padrões do modelo: {par['nao_enviados']}",
        f"- Padrões do modelo neste Ollama (`/api/show`): {srv['parametros_padrao']}",
        f"- Raciocínio: a chamada de verificação, sem `think`, voltou com "
        f"{summary['verificacao']['raciocinio_caracteres']} caracteres de raciocínio "
        "(`verificacao-chamada.json`). O raciocínio fica separado da resposta e não vai para a validação",
        f"- Laço: até {summary['max_tentativas']} tentativas por execução (`requirement_to_model`)",
        f"- Prompt inicial: {summary['prompt_caracteres']} caracteres (`prompt.txt`)",
        f"- Ambiente: Python {env['python']}, textX {env['textX']}, Jinja2 {env['Jinja2']}, {env['sistema']}",
        "",
        "## Execuções",
        "",
        "| Execução | Resultado | Tentativas | Tokens de entrada | Tokens de saída | Raciocínio (caracteres) "
        "| Resposta (caracteres) | Duração (s) | Tokens/s | Modelo servido |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for e in summary["execucoes"]:
        result = e["resultado"] + (f" ({e['motivo']})" if e.get("motivo") else "")
        out.append(
            f"| {e['execucao']} | {result} | {e['n_tentativas']} | {e['tokens_entrada']} | {e['tokens_saida']} | "
            f"{e['raciocinio_caracteres']} | {e['resposta_caracteres']} | {e['duracao_s']} | "
            f"{e['tokens_por_segundo']} | {', '.join(e['modelos_servidos'])} |"
        )
    total_in = sum(e["tokens_entrada"] for e in summary["execucoes"])
    total_out = sum(e["tokens_saida"] for e in summary["execucoes"])
    out += [
        "",
        f"Aceitas: {summary['aceitas']} de {len(summary['execucoes'])}; "
        f"na primeira tentativa: {summary['aceitas_na_primeira_tentativa']}. "
        f"Tokens somados: {total_in} de entrada e {total_out} de saída.",
        "",
        "Os tokens de saída (`eval_count`) somam raciocínio e resposta; o Ollama não dá a contagem separada, "
        "por isso a tabela traz os caracteres de cada parte. Os tokens de entrada (`prompt_eval_count`) "
        "incluem os que o servidor reaproveitou do cache. A duração é o tempo de parede da chamada, "
        "com o modelo já carregado pela chamada de verificação.",
        "",
        "## Comparação entre os modelos aceitos",
        "",
        f"Textos distintos: {summary['textos_distintos']}. Assinaturas distintas: {summary['assinaturas_distintas']}. "
        "A assinatura reúne o que o modelo declara (nomes, pinos, períodos, escala, regras e publicação) "
        "e ignora espaços, comentários e ordem.",
        "",
    ]
    if summary["referencia_da_rodada"] is None:
        out.append("Nenhuma execução foi aceita; nada a comparar.")
        return "\n".join(out) + "\n"

    first = summary["referencia_da_rodada"]["execucao"]
    out += [f"Base da comparação: execução {first} ({summary['referencia_da_rodada']['regra']}). "
            "Nenhum modelo desta rodada foi adotado no artigo.", ""]
    for c in summary["comparacao_com_a_referencia_da_rodada"]:
        if c["texto_identico"]:
            out.append(f"- Execução {c['execucao']}: texto idêntico ao da execução {first}.")
        elif not c["diferencas"]:
            out.append(f"- Execução {c['execucao']}: mesma assinatura; só muda a escrita (espaços ou comentários).")
        else:
            out.append(f"- Execução {c['execucao']}: difere em " + "; ".join(f"`{d}`" for d in c["diferencas"]) + ".")
    sizes_ = next(e for e in summary["execucoes"] if e["execucao"] == first)["tamanhos"]
    out += [
        "",
        f"Tamanhos na execução {first}: modelo com {sizes_['modelo_linhas']} linhas e "
        f"{sizes_['modelo_caracteres']} caracteres; projeto gerado com {sizes_['projeto_arquivos']} arquivos, "
        f"{sizes_['projeto_linhas']} linhas e {sizes_['projeto_caracteres']} caracteres.",
        "",
        f"## Comparação com o modelo do artigo (`{summary['modelo_do_artigo']['arquivo']}`)",
        "",
    ]
    for e in summary["execucoes"]:
        if e["resultado"] == "aceito":
            out.append(f"- Execução {e['execucao']}: {describe_vs_article(e)}.")
    out += ["", "Hashes e diffs do código gerado: `comparacao-do-codigo-gerado.txt`. "
            "Cópia do modelo do artigo: `modelo-do-artigo.node`."]
    return "\n".join(out) + "\n"


def load_reference(path):
    """Lê a rodada de referência (a do artigo) gravada por `cenario_llm.py`."""
    ref = json.loads((path / "resumo.json").read_text(encoding="utf8"))
    thinking = 0
    for file in sorted(path.glob("execucao-*.json")):
        for attempt in json.loads(file.read_text(encoding="utf8")).get("tentativas", []):
            usage = (attempt.get("mensagem") or {}).get("usage") or {}
            thinking += (usage.get("output_tokens_details") or {}).get("thinking_tokens") or 0
    prompt_file = path / "prompt.txt"
    prompt = prompt_file.read_text(encoding="utf8") if prompt_file.exists() else None
    return ref, thinking, prompt


def comparison_markdown(summary, ref_dir, prompt):
    ref, ref_thinking, ref_prompt = load_reference(ref_dir)
    new, old = summary["execucoes"], ref["execucoes"]
    det = summary["servidor"]["detalhes"]
    same_prompt = "não conferido" if ref_prompt is None else ("sim" if ref_prompt == prompt else "NÃO")
    rows = [
        ("Onde roda", "API da Anthropic", f"Ollama {summary['servidor']['versao']}, nesta máquina"),
        ("Modelo", f"`{ref['modelo_llm']}`",
         f"`{summary['modelo_llm']}` ({det.get('parameter_size')}, {det.get('quantization_level')})"),
        ("Prompt inicial (caracteres)", ref["prompt_caracteres"], summary["prompt_caracteres"]),
        ("Teto de saída", f"`max_tokens = {ref['parametros']['max_tokens']}`",
         f"`num_predict = {summary['parametros']['num_predict']}`"),
        ("Tentativas permitidas por execução", ref["max_tentativas"], summary["max_tentativas"]),
        ("Execuções", len(old), len(new)),
        ("Aceitas", ref["aceitas"], summary["aceitas"]),
        ("Aceitas na primeira tentativa", ref["aceitas_na_primeira_tentativa"], summary["aceitas_na_primeira_tentativa"]),
        ("Chamadas à LLM, somadas", sum(e["n_tentativas"] for e in old), sum(e["n_tentativas"] for e in new)),
        ("Tokens de entrada por execução", span([e["tokens_entrada"] for e in old]), span([e["tokens_entrada"] for e in new])),
        ("Tokens de saída por execução", span([e["tokens_saida"] for e in old]), span([e["tokens_saida"] for e in new])),
        ("Tokens de saída, somados", sum(e["tokens_saida"] for e in old), sum(e["tokens_saida"] for e in new)),
        ("Raciocínio", f"{ref_thinking} tokens (`usage`)",
         f"{span([e['raciocinio_caracteres'] for e in new])} caracteres por execução"),
        ("Duração por execução (s)", span([e["duracao_s"] for e in old]), span([e["duracao_s"] for e in new])),
        ("Textos distintos entre os aceitos", ref["textos_distintos"], summary["textos_distintos"]),
        ("Assinaturas distintas entre os aceitos", ref["assinaturas_distintas"], summary["assinaturas_distintas"]),
    ]
    out = [
        "# Comparação: Claude Sonnet 5.5 (API) e Qwen local (Ollama)",
        "",
        f"- Rodada de referência: `runs/{ref_dir.name}/` ({ref['data']})",
        f"- Rodada local: `runs/{summary['pasta']}/` ({summary['data']})",
        f"- Requisito: `{summary['requisito']}`. Prompt idêntico ao da rodada de referência: {same_prompt}",
        "- Mesmo laço (`requirement_to_model`), mesma validação e mesmos templates nas duas rodadas",
        "",
        f"| | {ref['modelo_llm']} | {summary['modelo_llm']} |",
        "| --- | --- | --- |",
    ]
    out += [f"| {label} | {a} | {b} |" for label, a, b in rows]
    out += ["", f"## Modelos desta rodada frente ao modelo do artigo (`{summary['modelo_do_artigo']['arquivo']}`)", ""]
    accepted = [e for e in new if e["resultado"] == "aceito"]
    out += [f"- Execução {e['execucao']}: {describe_vs_article(e)}." for e in accepted]
    out += [f"- Execução {e['execucao']}: {e['resultado']} ({e.get('motivo')})." for e in new if e["resultado"] != "aceito"]
    out += [
        "",
        "## Como ler",
        "",
        "- São cinco execuções de um requisito com cada LLM. Mostram o comportamento neste cenário; "
        "não são taxa de acerto.",
        "- Os tokens não são comparáveis um a um: cada modelo tem o seu tokenizador. No Qwen, a saída soma "
        "raciocínio e resposta.",
        "- A duração não compara os modelos: uma rodada usa a API e a outra o hardware desta máquina "
        "(parte do modelo roda na CPU).",
        "- Os parâmetros de amostragem ficaram no padrão de cada modelo e são diferentes entre eles.",
        "- O modelo adotado no artigo não mudou. Esta rodada só compara.",
    ]
    return "\n".join(out) + "\n"


def default_reference():
    found = sorted(p for p in (ROOT / "runs").glob("*-claude-sonnet-5-5") if (p / "resumo.json").exists())
    return found[-1] if found else None


# --- linha de comando ---------------------------------------------------------
def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("requirement_file")
    parser.add_argument("--runs", type=int, default=5, help="número de execuções (padrão: 5)")
    parser.add_argument("--model", default=MODEL, help=f"nome do modelo no Ollama (padrão: {MODEL})")
    parser.add_argument("--host", default=HOST, help=f"endereço do Ollama (padrão: {HOST})")
    parser.add_argument("--max-attempts", type=int, default=3)
    parser.add_argument("--num-ctx", type=int, default=20480, help="contexto, em tokens (padrão: 20480)")
    parser.add_argument("--num-predict", type=int, default=16000, help="teto de saída, em tokens (padrão: 16000)")
    parser.add_argument("--timeout", type=int, default=3600, help="limite por chamada, em segundos")
    parser.add_argument("--reference", help="pasta da rodada de referência (padrão: a última do Claude Sonnet 5.5)")
    parser.add_argument("--out", help="pasta do registro (padrão: runs/<data>-<modelo>)")
    args = parser.parse_args(argv)

    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")

    try:
        version = call(args.host, "/api/version").get("version")
        tags = call(args.host, "/api/tags").get("models", [])
        tag = next((m for m in tags if args.model in (m.get("name"), m.get("model"))), None)
        if tag is None:
            sys.exit(f"o modelo {args.model} não está no Ollama; instalados: {', '.join(m['name'] for m in tags)}")
        show = call(args.host, "/api/show", {"model": args.model})
    except SERVER_ERRORS as err:
        sys.exit(f"não consegui falar com o Ollama em {args.host}: {err}")

    req_path = Path(args.requirement_file)
    requirement = req_path.read_text(encoding="utf8")
    baseline_text = BASELINE.read_text(encoding="utf8")
    prompt = build_prompt(requirement)

    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    out_dir = Path(args.out) if args.out else ROOT / "runs" / f"{stamp}-{args.model.replace(':', '-')}"
    out_dir.mkdir(parents=True, exist_ok=False)
    write(out_dir / "prompt.txt", prompt)
    write(out_dir / "modelo-do-artigo.node", baseline_text)

    # Chamada de verificação com um prompt neutro: carrega o modelo com as mesmas opções,
    # mostra o formato da resposta e se o raciocínio vem ligado por padrão.
    print("chamada de verificação (prompt neutro)")
    body = request_body(args, NEUTRAL)
    started = time.monotonic()
    try:
        answer = call(args.host, "/api/chat", body, args.timeout)
    except SERVER_ERRORS as err:
        sys.exit(f"a chamada de verificação falhou: {err}")
    verification = {
        "objetivo": "carregar o modelo com as opções da rodada e registrar o formato e os padrões da resposta",
        "pedido": body,
        "duracao_s": round(time.monotonic() - started, 2),
        "resposta": answer,
        "raciocinio_caracteres": len((answer.get("message") or {}).get("thinking") or ""),
    }
    loaded = loaded_model(args.host, args.model)
    verification["modelo_carregado"] = loaded
    dump(out_dir / "verificacao-chamada.json", verification)

    # O `model_info` traz listas longas (vocabulário); ficam só os campos simples.
    info = {k: v for k, v in (show.get("model_info") or {}).items() if not isinstance(v, (list, dict))}
    dump(out_dir / "ollama-modelo.json", {
        "versao_do_ollama": version,
        "etiqueta": tag,
        "detalhes": show.get("details"),
        "parametros_padrao": show.get("parameters"),
        "capacidades": show.get("capabilities"),
        "model_info": info,
        "carregado": loaded,
    })

    meta = {
        "data": now(),
        "pasta": out_dir.name,
        "requisito": req_path.as_posix(),
        "modelo_llm": args.model,
        "forma_de_chamada": CALL_FORM,
        "parametros": {
            "model": args.model, "stream": False, "num_ctx": args.num_ctx,
            "num_predict": args.num_predict, "nao_enviados": NOT_SENT,
        },
        "servidor": {
            "host": args.host,
            "versao": version,
            "digest": tag.get("digest"),
            "detalhes": show.get("details") or {},
            "parametros_padrao": " ".join((show.get("parameters") or "").split()),
            "carregado": loaded,
        },
        "verificacao": {"raciocinio_caracteres": verification["raciocinio_caracteres"]},
        "max_tentativas": args.max_attempts,
        "prompt_caracteres": len(prompt),
        "ambiente": {
            "python": platform.python_version(),
            "sistema": platform.platform(),
            "textX": textx.__version__,
            "Jinja2": jinja2.__version__,
            "cpu": platform.processor(),
            "ram_gb": ram_gb(),
            "gpu": gpu(),
        },
    }

    records, fatal = [], None
    for index in range(1, args.runs + 1):
        print(f"execução {index} de {args.runs}")
        record, fatal = run_once(index, requirement, args)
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
    write(out_dir / "comparacao-do-codigo-gerado.txt", code_report(summary))
    ref_dir = Path(args.reference) if args.reference else default_reference()
    if ref_dir is not None:
        write(out_dir / "COMPARACAO.md", comparison_markdown(summary, ref_dir, prompt))
    print(f"registro em {out_dir}")
    if fatal:
        print(f"interrompido: {fatal}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
