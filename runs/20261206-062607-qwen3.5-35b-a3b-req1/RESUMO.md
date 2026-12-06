# Cenário com LLM local: examples/requisito_estufa.txt

- Data: 2026-12-06T06:26:54-03:00
- Modelo pedido: `qwen3.5:35b-a3b` (família qwen35moe, 34.7B parâmetros, quantização Q4_K_M, formato gguf, digest `72aac7c28be8`)
- Servidor: Ollama 0.40.16 em `http://127.0.0.1:11434`, na própria máquina. Modelo carregado com contexto de 20480 tokens; 22.3 GB carregados, 14.0 GB na GPU (63%) e o resto na CPU
- Hardware: GPU NVIDIA GeForce RTX 5060 Ti, 16311 MiB; CPU AMD64 Family 26 Model 68 Stepping 0, AuthenticAMD; 31.2 GB de RAM
- Forma de chamada: API nativa do Ollama (POST /api/chat) pela biblioteca padrão do Python (`urllib`); uma mensagem de usuário com o prompt inteiro; sem prompt de sistema, sem ferramentas e sem histórico
- Parâmetros enviados: `model`, `messages`, `stream = false`, `options.num_ctx = 20480` e `options.num_predict = 16000`. Não enviados, valem os padrões do modelo: system, think, temperature, top_p, top_k, presence_penalty, seed, format, keep_alive
- Padrões do modelo neste Ollama (`/api/show`): presence_penalty 1.5 temperature 1 top_k 20 top_p 0.95
- Raciocínio: a chamada de verificação, sem `think`, voltou com 653 caracteres de raciocínio (`verificacao-chamada.json`). O raciocínio fica separado da resposta e não vai para a validação
- Laço: até 3 tentativas por execução (`requirement_to_model`)
- Prompt inicial: 3431 caracteres (`prompt.txt`)
- Ambiente: Python 3.12.10, textX 4.4.0, Jinja2 3.1.6, Windows-11-10.0.26200-SP0

## Execuções

| Execução | Resultado | Tentativas | Tokens de entrada | Tokens de saída | Raciocínio (caracteres) | Resposta (caracteres) | Duração (s) | Tokens/s | Modelo servido |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | aceito | 1 | 1175 | 6514 | 20443 | 399 | 88.05 | 74.9 | qwen3.5:35b-a3b |
| 2 | aceito | 1 | 1175 | 4736 | 15022 | 392 | 63.44 | 74.8 | qwen3.5:35b-a3b |
| 3 | aceito | 1 | 1175 | 6471 | 20665 | 396 | 88.72 | 73.0 | qwen3.5:35b-a3b |

Aceitas: 3 de 3; na primeira tentativa: 3. Tokens somados: 3525 de entrada e 17721 de saída.

Os tokens de saída (`eval_count`) somam raciocínio e resposta; o Ollama não dá a contagem separada, por isso a tabela traz os caracteres de cada parte. Os tokens de entrada (`prompt_eval_count`) incluem os que o servidor reaproveitou do cache. A duração é o tempo de parede da chamada, com o modelo já carregado pela chamada de verificação.

## Comparação entre os modelos aceitos

Textos distintos: 3. Assinaturas distintas: 3. A assinatura reúne o que o modelo declara (nomes, pinos, períodos, escala, regras e publicação) e ignora espaços, comentários e ordem.

Base da comparação: execução 1 (primeira execução aceita, na ordem). Nenhum modelo desta rodada foi adotado no artigo.

- Execução 2: difere em `rules.ligar_sirene: só no primeiro`; `rules.ligar_ventilador: só no primeiro`; `rules.porta_aberta: só no segundo`; `rules.vent_on: só no segundo`.
- Execução 3: difere em `node: 'estufa_01' != 'estufa'`.

Tamanhos na execução 1: modelo com 10 linhas e 395 caracteres; projeto gerado com 4 arquivos, 292 linhas e 10131 caracteres.

## Comparação com o modelo do artigo (`examples/estufa.node`)

- Execução 1: difere em `rules.alarmar: só no primeiro`; `rules.ligar_sirene: só no segundo`; `rules.ligar_ventilador: só no segundo`; `rules.ventilar: só no primeiro`. Código gerado: igual, salvo comentários.
- Execução 2: difere em `rules.alarmar: só no primeiro`; `rules.porta_aberta: só no segundo`; `rules.vent_on: só no segundo`; `rules.ventilar: só no primeiro`. Código gerado: igual, salvo comentários.
- Execução 3: difere em `node: 'estufa_01' != 'estufa'`; `rules.alarmar: só no primeiro`; `rules.ligar_sirene: só no segundo`; `rules.ligar_ventilador: só no segundo`; `rules.ventilar: só no primeiro`. Código gerado: difere fora dos comentários.

Hashes e diffs do código gerado: `comparacao-do-codigo-gerado.txt`. Cópia do modelo do artigo: `modelo-do-artigo.node`.
