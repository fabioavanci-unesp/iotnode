# IoTNode: do requisito ao firmware ESP32 com LLM, DSL e templates

[English](README.md) | **Português**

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
   limites voltam para a LLM, com até 3 tentativas. Erros estruturais (regras D2 a
   D5, que tratam dos pinos) param o pipeline e voltam para a pessoa.
3. Templates Jinja2 geram o projeto ESP-IDF com FreeRTOS. A estrutura de tarefas
   fica fixa nos templates.

A linguagem não tem tarefas, prioridades, filas nem credenciais. SSID, senha e URI
do broker ficam no Kconfig do projeto gerado, nunca no modelo nem no prompt. O
gerador não põe data nem hora na saída: duas gerações do mesmo modelo dão arquivos
idênticos.

O metamodelo da linguagem está em [`docs/metamodelo-iotnode.png`](docs/metamodelo-iotnode.png).
Foi gerado pelo textX a partir da gramática e desenhado pelo PlantUML. As tarefas
FreeRTOS do firmware gerado estão em [`docs/fig2-tarefas.png`](docs/fig2-tarefas.png).

## Exemplo

O cenário do artigo é o nó de uma estufa. Os cinco passos abaixo vão do requisito
ao projeto compilado.

### 1. Requisito

Um texto em português (`examples/requisito_estufa.txt`):

> Quero um nó para uma estufa. Ele mede a temperatura com um sensor analógico TMP36
> no GPIO 32, a cada 5 segundos (temperatura em °C = leitura × 0,0806 − 50). Um
> sensor magnético no GPIO 27, com pull-up, indica a porta: 1 é porta aberta; leia a
> cada segundo. Quando a temperatura passar de 30 °C, ligue o ventilador no GPIO 26.
> Quando a porta estiver aberta, ligue a sirene no GPIO 25. Publique temperatura e
> porta no tópico estufa/01 a cada 10 segundos, com QoS 1.

### 2. Modelo

A LLM recebe o requisito e a gramática e devolve só o modelo. Este foi escrito pelo
Claude Sonnet 5.5 e está em `examples/estufa.node`:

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

### 3. Validação

O modelo passa pelo parser e pelas regras do ESP32:

```
$ python -m iotnode check examples/estufa.node
estufa.node: ACEITO
```

Um modelo com erro é barrado antes de existir código. Em `examples/erro_adc2.node`,
de outro nó, o sensor analógico está no GPIO 25:

```
$ python -m iotnode check examples/erro_adc2.node
erro_adc2.node: erro D4 (linha 5): GPIO 25 pertence ao ADC2, que o Wi-Fi também usa: com o rádio ativo a leitura pode falhar; use um pino do ADC1 (32, 33, 34, 35, 36 ou 39)
erro_adc2.node: REJEITADO
```

### 4. Geração

Do modelo aceito saem os quatro arquivos do projeto ESP-IDF, com 292 linhas no
total. O resultado está em `out/estufa01`.

```
$ python -m iotnode gen examples/estufa.node -o out/estufa01
estufa.node: ACEITO
  gerado out/estufa01/CMakeLists.txt
  gerado out/estufa01/main/CMakeLists.txt
  gerado out/estufa01/main/Kconfig.projbuild
  gerado out/estufa01/main/main.c
```

Cada linha do modelo tem um destino no código. A regra `ventilar`, por exemplo,
vira um trecho da tarefa de controle, no `main.c`:

```c
case SENSOR_TEMPERATURA:
    /* regra ventilar: ventilador on quando temperatura > 30.0 */
    actuator_set(ACT_VENTILADOR_GPIO, ACT_VENTILADOR_ACTIVE, sample.value > 30.0f);
    break;
```

### 5. Compilação

O projeto compila com o ESP-IDF v5.5.5 (`idf.py build`, alvo esp32), sem erros nem
avisos. A imagem `estufa_01.bin` tem 892.336 bytes.
**O firmware não foi gravado nem executado em placa.**

### Registros do exemplo

| O quê | Resultado | Registro em `runs/` |
| --- | --- | --- |
| Modelo pelo Claude Sonnet 5.5 (`claude-sonnet-5-5`), pela API | 5 de 5 execuções aceitas na primeira tentativa. O modelo acima é o da execução 1 | `20261204-100929-claude-sonnet-5-5/` |
| Modelo pelo Qwen3.5-35B-A3B (`qwen3.5:35b-a3b`), local, pelo Ollama | 5 de 5 execuções aceitas na primeira tentativa | `20261204-082534-qwen3.5-35b-a3b/` |
| Compilação | Sem erros nem avisos | `20261204-101244-idf-build/` |

São poucas execuções de um cenário: mostram o comportamento nele, não uma taxa de
acerto. Os registros ficam como foram gerados; alguns usam o nome antigo da etapa de
validação ("portão"). O `.gitattributes` mantém os arquivos de texto em LF, para os
SHA-256 dos registros baterem com os arquivos.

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

Esse script também precisa do pacote `anthropic` instalado, porque usa funções de
`cenario_llm.py`.

Por padrão, cada rodada faz cinco execuções (`--runs` muda o número), cada uma em uma
conversa nova, e cria uma pasta em `runs/` com o prompt, as respostas, as mensagens da
validação, os tokens e um `RESUMO.md`.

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
