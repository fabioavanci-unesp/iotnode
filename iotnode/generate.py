"""Geração determinística: modelo validado -> projeto ESP-IDF, por templates Jinja2.

O mesmo modelo produz sempre os mesmos bytes: não há data, hora nem ordem
dependente de dicionário na saída.
"""
import hashlib
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from .validate import ADC1_CHANNEL, period_ms

TEMPLATES = Path(__file__).with_name("templates")

# arquivo gerado -> template
OUTPUTS = {
    "CMakeLists.txt": "CMakeLists.txt.j2",
    "main/CMakeLists.txt": "main_CMakeLists.txt.j2",
    "main/Kconfig.projbuild": "Kconfig.projbuild.j2",
    "main/main.c": "main.c.j2",
}

C_OP = {">": ">", "<": "<", ">=": ">=", "<=": "<=", "==": "==", "!=": "!="}


def _num(value):
    """Número em texto C estável: 30.0 -> '30.0', 0.0806 -> '0.0806'."""
    text = repr(float(value))
    return text if ("." in text or "e" in text) else text + ".0"


def build_context(model, source_name, source_text):
    node = model.node
    actuators = [
        {
            "name": a.name,
            "c_name": a.name.upper(),
            "pin": a.pin,
            "active_level": 0 if a.active == "low" else 1,
        }
        for a in node.actuators
    ]
    act_by_name = {a["name"]: a for a in actuators}

    sensors = []
    for s in node.sensors:
        analog = s.__class__.__name__ == "AnalogSensor"
        item = {
            "name": s.name,
            "c_name": s.name.upper(),
            "kind": "analog" if analog else "digital",
            "pin": s.pin,
            "period_ms": period_ms(s.period),
            "rules": [],
        }
        if analog:
            item["adc_channel"] = ADC1_CHANNEL[s.pin]
            item["scale"] = _num(1.0 if s.scale is None else s.scale)
            item["offset"] = _num(0.0 if s.offset is None else s.offset)
            item["json_spec"] = "%.2f"
            item["json_arg"] = f"(double)value[SENSOR_{item['c_name']}]"
        else:
            item["pull"] = s.pull or "none"
            item["json_spec"] = "%d"
            item["json_arg"] = f"(int)value[SENSOR_{item['c_name']}]"
        sensors.append(item)
    sensor_by_name = {s["name"]: s for s in sensors}

    for r in node.rules:
        s = sensor_by_name[r.sensor.name]
        cond = f"sample.value {C_OP[r.op]} {_num(r.value)}f"
        s["rules"].append(
            {
                "name": r.name,
                "actuator": act_by_name[r.actuator.name],
                "state": r.state,
                "op": r.op,
                "value_text": _num(r.value),
                "c_expr": cond if r.state == "on" else f"!({cond})",
            }
        )

    pub_sensors = [sensor_by_name[s.name] for s in node.publish.sensors]
    json_format = "{" + ",".join(f'\\"{s["name"]}\\":{s["json_spec"]}' for s in pub_sensors) + "}"

    return {
        "source_name": source_name,
        "model_hash": hashlib.sha256(source_text.encode("utf8")).hexdigest()[:16],
        "node": {"name": node.name, "topic": node.topic},
        "sensors": sensors,
        "analog_sensors": [s for s in sensors if s["kind"] == "analog"],
        "digital_sensors": [s for s in sensors if s["kind"] == "digital"],
        "actuators": actuators,
        "publish": {
            "sensors": pub_sensors,
            "period_ms": period_ms(node.publish.period),
            "qos": 0 if node.publish.qos is None else node.publish.qos,
            "json_format": json_format,
        },
    }


def render(model, source_name, source_text):
    """Devolve {caminho relativo: conteúdo}."""
    env = Environment(
        loader=FileSystemLoader(str(TEMPLATES)),
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=True,
    )
    context = build_context(model, source_name, source_text)
    return {path: env.get_template(tpl).render(**context) for path, tpl in OUTPUTS.items()}


def write_project(files, out_dir):
    out_dir = Path(out_dir)
    for rel, content in files.items():
        target = out_dir / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf8", newline="\n")
    return sorted(files)
