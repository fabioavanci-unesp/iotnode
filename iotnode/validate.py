"""Etapa de validação: sintaxe (parser textX) + regras de domínio do ESP32 clássico.

As regras de domínio valem para o módulo ESP32-WROOM-32 com Wi-Fi ativo.
"""
from dataclasses import dataclass
from pathlib import Path

from textx import metamodel_from_file
from textx.exceptions import TextXError

GRAMMAR = Path(__file__).with_name("iotnode.tx")

# --- Fatos do hardware (ESP32-WROOM-32) -------------------------------------
USABLE_PINS = {0, 2, 4, 5, 12, 13, 14, 15, 16, 17, 18, 19, 21, 22, 23, 25, 26, 27,
               32, 33, 34, 35, 36, 39}
FLASH_PINS = set(range(6, 12))          # ligados à flash SPI do módulo
UART0_PINS = {1, 3}                     # console/gravação
INPUT_ONLY_PINS = {34, 35, 36, 39}      # sem driver de saída e sem pull-up/pull-down
STRAPPING_PINS = {0, 2, 5, 12, 15}      # lidos no boot
ADC1_CHANNEL = {36: 0, 39: 3, 32: 4, 33: 5, 34: 6, 35: 7}
ADC2_PINS = {0, 2, 4, 12, 13, 14, 15, 25, 26, 27}   # ADC2 é compartilhado com o Wi-Fi
PSRAM_PINS = {16, 17}                   # livres no WROOM-32, ocupados no WROVER

PERIOD_MS = {"ms": 1, "s": 1000, "min": 60000}
MAX_SENSORS = 8


@dataclass(frozen=True)
class Issue:
    level: str      # "erro" ou "aviso"
    code: str
    line: int
    message: str

    def __str__(self):
        return f"{self.level} {self.code} (linha {self.line}): {self.message}"


def metamodel():
    # auto_init_attributes=False: atributo opcional ausente fica None, não 0 ou "".
    return metamodel_from_file(str(GRAMMAR), auto_init_attributes=False)


def period_ms(period):
    return period.value * PERIOD_MS[period.unit]


def _line(model, obj):
    return model._tx_parser.pos_to_linecol(obj._tx_position)[0]


def _is_analog(sensor):
    return sensor.__class__.__name__ == "AnalogSensor"


def parse(text):
    """Devolve (modelo, problemas). Erro de sintaxe vira o problema S1."""
    try:
        return metamodel().model_from_str(text), []
    except TextXError as err:
        return None, [Issue("erro", "S1", err.line or 0, err.message)]


def check_domain(model):
    node = model.node
    issues = []

    def add(level, code, obj, message):
        issues.append(Issue(level, code, _line(model, obj), message))

    elements = list(node.sensors) + list(node.actuators)

    # D1 — nomes únicos
    seen = {}
    for obj in elements + list(node.rules):
        if obj.name in seen:
            add("erro", "D1", obj, f"nome '{obj.name}' já foi usado na linha {seen[obj.name]}")
        else:
            seen[obj.name] = _line(model, obj)

    # D2 — pino existente e livre no módulo
    for obj in elements:
        if obj.pin in FLASH_PINS:
            add("erro", "D2", obj, f"GPIO {obj.pin} é reservado à flash SPI do módulo")
        elif obj.pin in UART0_PINS:
            add("erro", "D2", obj, f"GPIO {obj.pin} é a UART0 do console e da gravação")
        elif obj.pin not in USABLE_PINS:
            add("erro", "D2", obj, f"GPIO {obj.pin} não existe ou não é exposto no ESP32-WROOM-32")
        elif obj.pin in STRAPPING_PINS:
            add("aviso", "W1", obj, f"GPIO {obj.pin} é pino de strapping; o nível no boot pode impedir a partida")
        elif obj.pin in PSRAM_PINS:
            add("aviso", "W2", obj, f"GPIO {obj.pin} fica ocupado pela PSRAM em módulos WROVER")

    # D3 — um pino, um elemento
    owner = {}
    for obj in elements:
        if obj.pin in owner:
            add("erro", "D3", obj, f"GPIO {obj.pin} já é usado por '{owner[obj.pin]}'")
        else:
            owner[obj.pin] = obj.name

    # D4 — sensor analógico só em ADC1
    for s in node.sensors:
        if _is_analog(s) and s.pin not in ADC1_CHANNEL:
            if s.pin in ADC2_PINS:
                add("erro", "D4", s, f"GPIO {s.pin} pertence ao ADC2, que o Wi-Fi também usa: com o rádio ativo "
                                     f"a leitura pode falhar; use um pino do ADC1 (32, 33, 34, 35, 36 ou 39)")
            elif s.pin in USABLE_PINS:
                add("erro", "D4", s, f"GPIO {s.pin} não tem canal de ADC; "
                                     f"use um pino do ADC1 (32, 33, 34, 35, 36 ou 39)")

    # D5 — pinos 34–39 são só entrada e não têm resistores internos
    for a in node.actuators:
        if a.pin in INPUT_ONLY_PINS:
            add("erro", "D5", a, f"GPIO {a.pin} é só de entrada e não pode acionar um atuador")
    for s in node.sensors:
        if not _is_analog(s) and s.pull and s.pin in INPUT_ONLY_PINS:
            add("erro", "D5", s, f"GPIO {s.pin} não tem {s.pull} interno; use resistor externo")

    # D6 — um atuador, uma regra
    driven = {}
    for r in node.rules:
        if r.actuator.name in driven:
            add("erro", "D6", r, f"atuador '{r.actuator.name}' já é comandado pela regra '{driven[r.actuator.name]}'")
        else:
            driven[r.actuator.name] = r.name

    # D7 — sensor digital só compara com 0 ou 1, por igualdade
    for r in node.rules:
        if not _is_analog(r.sensor) and (r.value not in (0.0, 1.0) or r.op not in ("==", "!=")):
            add("erro", "D7", r, f"sensor digital '{r.sensor.name}' só aceita '== 0', '== 1', '!= 0' ou '!= 1'")

    # D8 — limites numéricos
    for s in node.sensors:
        if period_ms(s.period) < 10:
            add("erro", "D8", s, "período de leitura menor que 10 ms")
    if period_ms(node.publish.period) < 1000:
        add("erro", "D8", node.publish, "período de publicação menor que 1 s")
    if node.publish.qos is not None and node.publish.qos not in (0, 1, 2):
        add("erro", "D8", node.publish, "qos deve ser 0, 1 ou 2")
    if len(node.sensors) > MAX_SENSORS:
        add("erro", "D8", node, f"mais de {MAX_SENSORS} sensores")

    return sorted(issues, key=lambda i: (i.line, i.code))


def check(text):
    """Validação completa. Devolve (modelo ou None, problemas)."""
    model, issues = parse(text)
    if model is None:
        return None, issues
    return model, check_domain(model)


def has_errors(issues):
    return any(i.level == "erro" for i in issues)
