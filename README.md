# IoTNode: from requirement to ESP32 firmware with LLM, DSL and templates

**English** | [Português](README.pt-BR.md)

Artifacts of the paper *Do requisito ao firmware: um pipeline híbrido com LLM, DSL e
templates para nós IoT baseados em ESP32* ("From requirement to firmware: a hybrid
pipeline with LLM, DSL and templates for ESP32-based IoT nodes"), written for the
course Arquitetura de Software: Teoria e Prática 2026 (PPGCC/Unesp, Brazil).

The repository holds the IoTNode DSL, the validation step, the templates, the
examples, the project generated for the scenario, the records of the runs with two
LLMs and the build log.

The paper, the requirement, the prompt and the tool's messages are in Portuguese.

![Pipeline](docs/fig1-pipeline.png)

## How it works

1. The LLM reads the requirement in plain text and writes only a model in the
   IoTNode textual DSL.
2. The validation step (textX parser plus ESP32 hardware rules) accepts or rejects
   the model before any code exists. Syntax, name, rule and limit errors go back to
   the LLM, for up to 3 attempts. Structural errors (rules D2 to D5, about pins) stop
   the pipeline and go back to the person.
3. Jinja2 templates generate the ESP-IDF project with FreeRTOS. The task structure is
   fixed in the templates.

The language has no tasks, priorities, queues or credentials. SSID, password and
broker URI live in the Kconfig of the generated project, never in the model or in the
prompt. The generator writes no date or time to its output: two generations of the
same model give identical files.

The metamodel of the language is in [`docs/metamodelo-iotnode.png`](docs/metamodelo-iotnode.png).
textX generated it from the grammar and PlantUML drew it. The FreeRTOS tasks of the
generated firmware are in [`docs/fig2-tarefas.png`](docs/fig2-tarefas.png).

## Example

The scenario of the paper is a greenhouse node. The five steps below go from the
requirement to the compiled project.

### 1. Requirement

A text in Portuguese (`examples/requisito_estufa.txt`):

> Quero um nó para uma estufa. Ele mede a temperatura com um sensor analógico TMP36
> no GPIO 32, a cada 5 segundos (temperatura em °C = leitura × 0,0806 − 50). Um
> sensor magnético no GPIO 27, com pull-up, indica a porta: 1 é porta aberta; leia a
> cada segundo. Quando a temperatura passar de 30 °C, ligue o ventilador no GPIO 26.
> Quando a porta estiver aberta, ligue a sirene no GPIO 25. Publique temperatura e
> porta no tópico estufa/01 a cada 10 segundos, com QoS 1.

In English: a node for a greenhouse. It measures temperature with an analog TMP36
sensor on GPIO 32, every 5 seconds (temperature in °C = reading × 0.0806 − 50). A
magnetic sensor on GPIO 27, with pull-up, tells the door state: 1 means open; read it
every second. Above 30 °C, turn on the fan on GPIO 26. With the door open, turn on
the siren on GPIO 25. Publish temperature and door to the topic `estufa/01` every 10
seconds, with QoS 1.

### 2. Model

The LLM gets the requirement and the grammar and returns only the model. This one was
written by Claude Sonnet 5.5 and is in `examples/estufa.node`:

```
node estufa_01 {
    mqtt topic "estufa/01"

    sensor temperatura analog pin 32 every 5 s scale 0.0806 offset -50.0 unit "°C"
    sensor porta digital pin 27 every 1 s pullup

    actuator ventilador pin 26
    actuator sirene pin 25

    rule ventilar: ventilador on when temperatura > 30.0
    rule alarmar: sirene on when porta == 1

    publish temperatura, porta every 10 s qos 1
}
```

### 3. Validation

The model goes through the parser and the ESP32 rules (`ACEITO` means accepted):

```
$ python -m iotnode check examples/estufa.node
estufa.node: ACEITO
```

A model with an error is stopped before any code exists. In
`examples/erro_adc2.node`, from another node, the analog sensor is on GPIO 25:

```
$ python -m iotnode check examples/erro_adc2.node
erro_adc2.node: erro D4 (linha 5): GPIO 25 pertence ao ADC2, que o Wi-Fi também usa: com o rádio ativo a leitura pode falhar; use um pino do ADC1 (32, 33, 34, 35, 36 ou 39)
erro_adc2.node: REJEITADO
```

The message says: error D4 (line 5): GPIO 25 belongs to ADC2, which Wi-Fi also uses;
with the radio on the reading may fail; use an ADC1 pin (32, 33, 34, 35, 36 or 39).
`REJEITADO` means rejected.

### 4. Generation

The accepted model gives the four files of the ESP-IDF project, 292 lines in total.
The result is in `out/estufa01`.

```
$ python -m iotnode gen examples/estufa.node -o out/estufa01
estufa.node: ACEITO
  gerado out/estufa01/CMakeLists.txt
  gerado out/estufa01/main/CMakeLists.txt
  gerado out/estufa01/main/Kconfig.projbuild
  gerado out/estufa01/main/main.c
```

Each line of the model has a place in the code. The rule `ventilar`, for example,
becomes part of the control task, in `main.c`:

```c
case SENSOR_TEMPERATURA:
    /* regra ventilar: ventilador on quando temperatura > 30.0 */
    actuator_set(ACT_VENTILADOR_GPIO, ACT_VENTILADOR_ACTIVE, sample.value > 30.0f);
    break;
```

### 5. Build

The project builds with ESP-IDF v5.5.5 (`idf.py build`, target esp32), with no errors
and no warnings. The image `estufa_01.bin` has 892,336 bytes.
**The firmware was not flashed or run on a board.**

### Records of the example

| What | Result | Record in `runs/` |
| --- | --- | --- |
| Model by Claude Sonnet 5.5 (`claude-sonnet-5-5`), through the API | 5 of 5 runs accepted on the first attempt. The model above is the one from run 1 | `20261204-100929-claude-sonnet-5-5/` |
| Model by Qwen3.5-35B-A3B (`qwen3.5:35b-a3b`), local, through Ollama | 5 of 5 runs accepted on the first attempt | `20261204-082534-qwen3.5-35b-a3b/` |
| Build | No errors, no warnings | `20261204-101244-idf-build/` |

These are a few runs of one scenario: they show the behavior in it, not a success
rate. The records are kept as they were generated; some use the old name of the
validation step ("portão"). The `.gitattributes` keeps text files in LF, so the
SHA-256 values in the records match the files.

## Installation

```
python -m pip install -r requirements.txt
```

Tested with Python 3.13 and 3.12.10, textX 4.4.0 and Jinja2 3.1.6. On Windows, set
`PYTHONUTF8=1` before running: the requirement has characters outside cp1252.

## Usage

Run from the root of the repository.

```
python -m iotnode check examples/estufa.node                 # validates a model
python -m iotnode gen examples/estufa.node -o out/estufa01   # validates and generates the ESP-IDF project
python -m iotnode prompt examples/requisito_estufa.txt       # prints the LLM prompt
python examples/demo_pipeline.py                             # repair loop with scripted answers
```

The files `examples/erro_*.node` are models rejected by the validation (syntax,
rules, pins and ADC2 with Wi-Fi).

## Running the scenario with an LLM

With Claude, through the API (the key goes in `API_CLAUDE_KEY` or `ANTHROPIC_API_KEY`):

```
python -m pip install anthropic
python examples/cenario_llm.py examples/requisito_estufa.txt
```

With a local LLM, through Ollama (running, with the model already pulled):

```
python examples/cenario_ollama.py examples/requisito_estufa.txt
```

This script also needs the `anthropic` package installed, because it uses functions
from `cenario_llm.py`.

By default, each round makes five runs (`--runs` changes the number), each one in a
new conversation, and creates a folder in `runs/` with the prompt, the answers, the
validation messages, the tokens and a `RESUMO.md`.

## Building the generated firmware

Requires ESP-IDF exported in the terminal. The project was built with v5.5.5.

```
cd out/estufa01
idf.py set-target esp32
idf.py menuconfig      # SSID, password and broker URI (optional if you only build)
idf.py build
```

On Windows, build a copy of the project in a folder with a short path: the build
creates thousands of files and may go over the 260-character limit.

## Files

```
iotnode/iotnode.tx           textX grammar (it also defines the metamodel)
iotnode/validate.py          parser and domain rules for the ESP32-WROOM-32
iotnode/generate.py          context and rendering of the templates
iotnode/templates/           Jinja2 templates of the ESP-IDF project
iotnode/prompt.py            builds the prompt and the repair prompt
iotnode/prompt_example.txt   example embedded in the prompt
iotnode/pipeline.py          generation and repair loop
iotnode/__main__.py          command line
examples/                    requirements, valid and invalid models, demo and scenarios
out/estufa01/                project generated from examples/estufa.node
runs/                        records of the LLM runs and of the build
docs/                        figures of the pipeline, the tasks and the metamodel
```

## Authors

Fábio Silveira, Gustavo Alves Harlocchi and Lucas Evangelista Thichaki (PPGCC/Unesp).

## License

MIT. See [LICENSE](LICENSE).
