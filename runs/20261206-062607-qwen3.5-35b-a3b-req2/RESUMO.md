# Cenário com LLM local: examples/requisito_estufa_2.txt

- Data: 2026-12-06T06:31:05-03:00
- Modelo pedido: `qwen3.5:35b-a3b` (família qwen35moe, 34.7B parâmetros, quantização Q4_K_M, formato gguf, digest `72aac7c28be8`)
- Servidor: Ollama 0.40.16 em `http://127.0.0.1:11434`, na própria máquina. Modelo carregado com contexto de 20480 tokens; 22.3 GB carregados, 14.0 GB na GPU (63%) e o resto na CPU
- Hardware: GPU NVIDIA GeForce RTX 5060 Ti, 16311 MiB; CPU AMD64 Family 26 Model 68 Stepping 0, AuthenticAMD; 31.2 GB de RAM
- Forma de chamada: API nativa do Ollama (POST /api/chat) pela biblioteca padrão do Python (`urllib`); uma mensagem de usuário com o prompt inteiro; sem prompt de sistema, sem ferramentas e sem histórico
- Parâmetros enviados: `model`, `messages`, `stream = false`, `options.num_ctx = 20480` e `options.num_predict = 16000`. Não enviados, valem os padrões do modelo: system, think, temperature, top_p, top_k, presence_penalty, seed, format, keep_alive
- Padrões do modelo neste Ollama (`/api/show`): presence_penalty 1.5 temperature 1 top_k 20 top_p 0.95
- Raciocínio: a chamada de verificação, sem `think`, voltou com 797 caracteres de raciocínio (`verificacao-chamada.json`). O raciocínio fica separado da resposta e não vai para a validação
- Laço: até 3 tentativas por execução (`requirement_to_model`)
- Prompt inicial: 3333 caracteres (`prompt.txt`)
- Ambiente: Python 3.12.10, textX 4.4.0, Jinja2 3.1.6, Windows-11-10.0.26200-SP0

## Execuções

| Execução | Resultado | Tentativas | Tokens de entrada | Tokens de saída | Raciocínio (caracteres) | Resposta (caracteres) | Duração (s) | Tokens/s | Modelo servido |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | aceito | 3 | 3849 | 16434 | 54830 | 1040 | 226.0 | 73.5 | qwen3.5:35b-a3b |
| 2 | aceito | 1 | 1161 | 7792 | 25470 | 399 | 104.52 | 74.9 | qwen3.5:35b-a3b |
| 3 | aceito | 1 | 1161 | 5060 | 15807 | 380 | 67.45 | 75.2 | qwen3.5:35b-a3b |

Aceitas: 3 de 3; na primeira tentativa: 2. Tokens somados: 6171 de entrada e 29286 de saída.

Os tokens de saída (`eval_count`) somam raciocínio e resposta; o Ollama não dá a contagem separada, por isso a tabela traz os caracteres de cada parte. Os tokens de entrada (`prompt_eval_count`) incluem os que o servidor reaproveitou do cache. A duração é o tempo de parede da chamada, com o modelo já carregado pela chamada de verificação.

## Comparação entre os modelos aceitos

Textos distintos: 3. Assinaturas distintas: 3. A assinatura reúne o que o modelo declara (nomes, pinos, períodos, escala, regras e publicação) e ignora espaços, comentários e ordem.

Base da comparação: execução 1 (primeira execução aceita, na ordem). Nenhum modelo desta rodada foi adotado no artigo.

- Execução 2: difere em `actuators.vent: só no primeiro`; `actuators.ventilador: só no segundo`; `publish.sensors: ['temp', 'porta'] != ['temperatura', 'porta']`; `rules.liga_vent: só no primeiro`; `rules.ligar_sirene: só no segundo`; `rules.ligar_ventilador: só no segundo`; `rules.toca_sirene: só no primeiro`; `sensors.temp: só no primeiro`; `sensors.temperatura: só no segundo`.
- Execução 3: difere em `actuators.vent: só no primeiro`; `actuators.ventilador: só no segundo`; `rules.liga_vent: só no primeiro`; `rules.ligar_ventilador: só no segundo`; `rules.toca_sirene: só no primeiro`; `rules.tocar_sirene: só no segundo`.

Tamanhos na execução 1: modelo com 10 linhas e 354 caracteres; projeto gerado com 4 arquivos, 292 linhas e 9992 caracteres.

## Comparação com o modelo do artigo (`examples/estufa.node`)

- Execução 1: difere em `actuators.vent: só no segundo`; `actuators.ventilador: só no primeiro`; `publish.sensors: ['temperatura', 'porta'] != ['temp', 'porta']`; `rules.alarmar: só no primeiro`; `rules.liga_vent: só no segundo`; `rules.toca_sirene: só no segundo`; `rules.ventilar: só no primeiro`; `sensors.temp: só no segundo`; `sensors.temperatura: só no primeiro`. Código gerado: difere fora dos comentários.
- Execução 2: difere em `rules.alarmar: só no primeiro`; `rules.ligar_sirene: só no segundo`; `rules.ligar_ventilador: só no segundo`; `rules.ventilar: só no primeiro`. Código gerado: igual, salvo comentários.
- Execução 3: difere em `publish.sensors: ['temperatura', 'porta'] != ['temp', 'porta']`; `rules.alarmar: só no primeiro`; `rules.ligar_ventilador: só no segundo`; `rules.tocar_sirene: só no segundo`; `rules.ventilar: só no primeiro`; `sensors.temp: só no segundo`; `sensors.temperatura: só no primeiro`. Código gerado: difere fora dos comentários.

Hashes e diffs do código gerado: `comparacao-do-codigo-gerado.txt`. Cópia do modelo do artigo: `modelo-do-artigo.node`.
