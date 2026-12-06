# IoTNode: do requisito ao firmware ESP32 com LLM, DSL e templates

Artefatos do artigo *Do requisito ao firmware: um pipeline híbrido com LLM, DSL e
templates para nós IoT baseados em ESP32*, escrito para a disciplina Arquitetura de
Software: Teoria e Prática 2026 (PPGCC/Unesp).

O repositório traz a DSL IoTNode, a etapa de validação, os templates, os exemplos,
o projeto gerado para o cenário, o registro das execuções com duas LLMs e o log da
compilação.

![Pipeline](docs/fig1-pipeline.png)

## Como funciona

1. A LLM lê o requisito em texto e escreve só um modelo na DSL textual IoTNode.
2. A etapa de validação (parser textX e regras de hardware do ESP32) aceita ou
   rejeita o modelo antes de existir código. Erros de sintaxe, nomes, regras e
   limites voltam para a LLM, com até 3 tentativas. Erros de pino param o pipeline
   e voltam para a pessoa.
3. Templates Jinja2 geram o projeto ESP-IDF com FreeRTOS. A estrutura de tarefas
   fica fixa nos templates.

A linguagem não tem tarefas, prioridades, filas nem credenciais. SSID, senha e URI
do broker ficam no Kconfig do projeto gerado, nunca no modelo nem no prompt. O
gerador não põe data nem hora na saída: duas gerações do mesmo modelo dão arquivos
idênticos.

O modelo do cenário (uma estufa), escrito pelo Claude Sonnet 5.5:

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

O metamodelo da linguagem está em [`docs/metamodelo-iotnode.png`](docs/metamodelo-iotnode.png).
Foi gerado pelo textX a partir da gramática e desenhado pelo PlantUML. As tarefas
FreeRTOS do firmware gerado estão em [`docs/fig2-tarefas.png`](docs/fig2-tarefas.png).

## Instalação

```
python -m pip install -r requirements.txt
```

Testado com Python 3.13 e 3.12.10, textX 4.4.0 e Jinja2 3.1.6. No Windows, defina
`PYTHONUTF8=1` antes de rodar: o requisito tem caracteres fora do cp1252.

## Uso

Rode a partir da raiz do repositório.

```
python -m iotnode check examples/estufa.node                 # valida um modelo
python -m iotnode gen examples/estufa.node -o out/estufa01   # valida e gera o projeto ESP-IDF
python -m iotnode prompt examples/requisito_estufa.txt       # imprime o prompt da LLM
python examples/demo_pipeline.py                             # laço com respostas roteirizadas
```

Os arquivos `examples/erro_*.node` mostram modelos rejeitados pela validação
(sintaxe, regras, pinos e ADC2 com Wi-Fi).

## Rodar o cenário com uma LLM

Com o Claude, pela API (a chave fica em `API_CLAUDE_KEY` ou `ANTHROPIC_API_KEY`):

```
python -m pip install anthropic
python examples/cenario_llm.py examples/requisito_estufa.txt
```

Com uma LLM local, pelo Ollama (no ar, com o modelo já baixado):

```
python examples/cenario_ollama.py examples/requisito_estufa.txt
```

Por padrão, cada rodada faz cinco execuções (`--runs` muda o número), cada uma em uma
conversa nova, e cria uma pasta em `runs/` com o prompt, as respostas, as mensagens da
validação, os tokens e um `RESUMO.md`.

O mesmo cenário tem mais duas redações do requisito:
`examples/requisito_estufa_2.txt` (coloquial) e `examples/requisito_estufa_3.txt` (em
tópicos). Para comparar rodadas já registradas:

```
python examples/compara_redacoes.py --out <pasta> runs/<rodada 1> runs/<rodada 2> ...
```

O script não chama LLM, mas precisa do pacote `anthropic` instalado, porque usa
funções de `cenario_llm.py`.

## Compilar o firmware gerado

Requer o ESP-IDF exportado no terminal. O projeto foi compilado com a v5.5.5.

```
cd out/estufa01
idf.py set-target esp32
idf.py menuconfig      # SSID, senha e URI do broker (opcional para só compilar)
idf.py build
```

No Windows, compile uma cópia do projeto em uma pasta de caminho curto: o build cria
milhares de arquivos e pode passar do limite de 260 caracteres.

## O que foi executado

- Validação e geração: executadas com os exemplos de `examples/`.
- LLM, cenário da estufa, em 04/12/2026:
  - Claude Sonnet 5.5 (`claude-sonnet-5-5`), pela API: 5 de 5 execuções aceitas na
    primeira tentativa. O modelo adotado é o da execução 1 (`examples/estufa.node`).
    Registro em `runs/20261204-100929-claude-sonnet-5-5/`.
  - Qwen3.5-35B-A3B (`qwen3.5:35b-a3b`), local, pelo Ollama: 5 de 5 execuções
    aceitas na primeira tentativa. Registro e comparação com o Sonnet em
    `runs/20261204-082534-qwen3.5-35b-a3b/`.
- LLM, três redações do requisito da estufa, em 06/12/2026: três execuções de cada
  redação com cada LLM, 18 no total. Registros em `runs/20261206-062607-*`; a
  comparação está em `runs/20261206-062607-redacoes/COMPARACAO.md`.
  - As 18 foram aceitas. Claude Sonnet 5.5: 9 de 9 na primeira tentativa. Qwen: 7 de
    9 na primeira; as outras duas passaram pelo laço de reparo (três e duas
    tentativas).
  - Frente ao modelo adotado, só mudam nomes (nó, sensor, atuador e regras). O código
    gerado é igual ao do modelo adotado, salvo comentários, nas 9 do Sonnet e em 6
    das 9 do Qwen.
- Essas execuções mostram o comportamento em um cenário. Não são taxa de acerto, e o
  laço de reparo foi acionado só duas vezes.
- Firmware: `out/estufa01` compila com o ESP-IDF v5.5.5 (`idf.py build`, alvo
  esp32), sem erros nem avisos. Registro em `runs/20261204-101244-idf-build/`.
  **O firmware não foi gravado nem executado em placa.**

Os registros em `runs/` são evidência e ficam como foram gerados. Alguns usam o nome
antigo da etapa de validação ("portão"). O `.gitattributes` mantém os arquivos de
texto em LF, para os SHA-256 dos registros baterem com os arquivos.

## Arquivos

```
iotnode/iotnode.tx           gramática textX (também define o metamodelo)
iotnode/validate.py          parser e regras de domínio do ESP32-WROOM-32
iotnode/generate.py          contexto e renderização dos templates
iotnode/templates/           templates Jinja2 do projeto ESP-IDF
iotnode/prompt.py            montagem do prompt e do prompt de reparo
iotnode/prompt_example.txt   exemplo embutido no prompt
iotnode/pipeline.py          laço de geração e reparo
iotnode/__main__.py          linha de comando
examples/                    requisitos, modelos válidos e inválidos, demo e cenários
out/estufa01/                projeto gerado a partir de examples/estufa.node
runs/                        registros das execuções com as LLMs e da compilação
docs/                        figuras do pipeline, das tarefas e do metamodelo
```

## Autores

Fábio Silveira, Gustavo Alves Harlocchi e Lucas Evangelista Thichaki (PPGCC/Unesp).

## Licença

MIT. Veja [LICENSE](LICENSE).
