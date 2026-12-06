"""Pipeline completo: requisito -> (LLM) -> modelo -> validação -> projeto ESP-IDF.

A LLM é um parâmetro: qualquer função que receba um prompt e devolva texto.
"""
from .generate import render
from .prompt import build_prompt, build_repair_prompt
from .validate import check, has_errors


# Só estes problemas voltam para a LLM. Erros de pino (D2 a D5) refletem a fiação
# descrita no requisito: quem decide a troca é a pessoa, não o modelo de linguagem.
REPAIRABLE = {"S1", "D1", "D6", "D7", "D8"}


class PipelineError(Exception):
    pass


def requirement_to_model(requirement, llm, max_attempts=3, log=print):
    """Laço de geração e reparo. Devolve (texto do modelo, modelo, avisos)."""
    prompt = build_prompt(requirement)
    for attempt in range(1, max_attempts + 1):
        text = llm(prompt).strip()
        if text.startswith("FALTA:"):
            raise PipelineError(f"requisito incompleto — {text}")
        model, issues = check(text)
        if model is not None and not has_errors(issues):
            log(f"tentativa {attempt}: aceito")
            return text, model, issues
        log(f"tentativa {attempt}: rejeitado")
        for issue in issues:
            log(f"  {issue}")
        hardware = [i for i in issues if i.level == "erro" and i.code not in REPAIRABLE]
        if hardware:
            raise PipelineError("requisito incompatível com a placa — " + "; ".join(i.message for i in hardware))
        prompt = build_repair_prompt(requirement, text, issues)
    raise PipelineError(f"modelo rejeitado após {max_attempts} tentativas")


def requirement_to_project(requirement, llm, source_name="modelo.node", **kwargs):
    text, model, warnings = requirement_to_model(requirement, llm, **kwargs)
    return text, render(model, source_name, text), warnings
