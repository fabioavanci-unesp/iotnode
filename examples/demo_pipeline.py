"""Exercita o laço de geração e reparo com respostas ROTEIRIZADAS no lugar da LLM.

Serve para mostrar o comportamento do pipeline; não mede nenhuma LLM.
Uso: python3 examples/demo_pipeline.py   (a partir da raiz do protótipo)
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from iotnode.pipeline import PipelineError, requirement_to_model  # noqa: E402

EX = ROOT / "examples"
estufa_ok = (EX / "estufa.node").read_text(encoding="utf8")
estufa_slip = estufa_ok.replace("pin 32 every 5 s", "pin 32 each 5 s")
horta = (EX / "erro_adc2.node").read_text(encoding="utf8")


def scripted(*answers):
    queue = list(answers)
    return lambda prompt: queue.pop(0)


cases = [
    ("A. resposta correta de primeira", "requisito_estufa.txt", scripted(estufa_ok)),
    ("B. deslize de sintaxe, corrigido no reparo", "requisito_estufa.txt", scripted(estufa_slip, estufa_ok)),
    ("C. requisito pede pino do ADC2", "requisito_horta.txt", scripted(horta)),
    ("D. requisito incompleto", "requisito_horta.txt", scripted("FALTA: o limiar da bomba não foi informado")),
]
for title, req_file, llm in cases:
    print(f"--- {title}")
    try:
        requirement_to_model((EX / req_file).read_text(encoding="utf8"), llm)
    except PipelineError as err:
        print(f"PIPELINE PAROU: {err}")
