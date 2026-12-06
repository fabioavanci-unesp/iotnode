"""Montagem do prompt da etapa que leva o requisito ao modelo."""
from pathlib import Path

HERE = Path(__file__).parent

SYSTEM = """Você converte requisitos de um nó IoT em um modelo na linguagem IoTNode.
Responda APENAS com o modelo, sem explicações e sem cercas de código.

Regras da linguagem:
- O modelo segue exatamente a gramática abaixo.
- A placa é um ESP32-WROOM-32 com Wi-Fi ativo.
- Sensor analógico só pode usar os GPIOs 32, 33, 34, 35, 36 ou 39 (ADC1).
- GPIOs 34, 35, 36 e 39 são só de entrada e não têm pull-up nem pull-down.
- Não use os GPIOs 1, 3 e 6 a 11.
- Cada GPIO pertence a um único sensor ou atuador.
- Cada atuador é comandado por no máximo uma regra.
- Sensor digital vale 0 ou 1 e só é comparado com '== 0', '== 1', '!= 0' ou '!= 1'.
- Não inclua SSID, senha nem endereço do broker: eles não fazem parte da linguagem.
- Se o requisito não informar um pino, um período ou um limiar, NÃO invente: responda
  com uma única linha começando por 'FALTA:' e diga o que falta.
"""


def build_prompt(requirement, grammar=None, example=None):
    grammar = grammar or (HERE / "iotnode.tx").read_text(encoding="utf8")
    example = example or (HERE / "prompt_example.txt").read_text(encoding="utf8")
    return (
        f"{SYSTEM}\n"
        f"### Gramática (textX)\n{grammar}\n"
        f"### Exemplo\n{example}\n"
        f"### Requisito\n{requirement.strip()}\n\n"
        f"### Modelo\n"
    )


def build_repair_prompt(requirement, model_text, issues):
    lines = "\n".join(f"- {i}" for i in issues)
    return (
        f"{build_prompt(requirement)}{model_text.strip()}\n\n"
        f"### Problemas encontrados pelo validador\n{lines}\n\n"
        f"Corrija apenas o necessário e responda com o modelo completo.\n\n"
        f"### Modelo corrigido\n"
    )
