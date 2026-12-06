# Cenário com LLM local: examples/requisito_estufa_3.txt

- Data: 2026-12-06T06:37:54-03:00
- Modelo pedido: `qwen3.5:35b-a3b` (família qwen35moe, 34.7B parâmetros, quantização Q4_K_M, formato gguf, digest `72aac7c28be8`)
- Servidor: Ollama 0.40.16 em `http://127.0.0.1:11434`, na própria máquina. Modelo carregado com contexto de 20480 tokens; 22.3 GB carregados, 14.0 GB na GPU (63%) e o resto na CPU
- Hardware: GPU NVIDIA GeForce RTX 5060 Ti, 16311 MiB; CPU AMD64 Family 26 Model 68 Stepping 0, AuthenticAMD; 31.2 GB de RAM
- Forma de chamada: API nativa do Ollama (POST /api/chat) pela biblioteca padrão do Python (`urllib`); uma mensagem de usuário com o prompt inteiro; sem prompt de sistema, sem ferramentas e sem histórico
- Parâmetros enviados: `model`, `messages`, `stream = false`, `options.num_ctx = 20480` e `options.num_predict = 16000`. Não enviados, valem os padrões do modelo: system, think, temperature, top_p, top_k, presence_penalty, seed, format, keep_alive
- Padrões do modelo neste Ollama (`/api/show`): presence_penalty 1.5 temperature 1 top_k 20 top_p 0.95
- Raciocínio: a chamada de verificação, sem `think`, voltou com 675 caracteres de raciocínio (`verificacao-chamada.json`). O raciocínio fica separado da resposta e não vai para a validação
- Laço: até 3 tentativas por execução (`requirement_to_model`)
- Prompt inicial: 3322 caracteres (`prompt.txt`)
- Ambiente: Python 3.12.10, textX 4.4.0, Jinja2 3.1.6, Windows-11-10.0.26200-SP0

## Execuções

| Execução | Resultado | Tentativas | Tokens de entrada | Tokens de saída | Raciocínio (caracteres) | Resposta (caracteres) | Duração (s) | Tokens/s | Modelo servido |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | aceito | 1 | 1160 | 5914 | 19735 | 385 | 79.94 | 74.9 | qwen3.5:35b-a3b |
| 2 | aceito | 2 | 2527 | 11256 | 37215 | 790 | 151.59 | 74.7 | qwen3.5:35b-a3b |
| 3 | aceito | 1 | 1160 | 4265 | 13659 | 387 | 56.84 | 75.6 | qwen3.5:35b-a3b |

Aceitas: 3 de 3; na primeira tentativa: 2. Tokens somados: 4847 de entrada e 21435 de saída.

Os tokens de saída (`eval_count`) somam raciocínio e resposta; o Ollama não dá a contagem separada, por isso a tabela traz os caracteres de cada parte. Os tokens de entrada (`prompt_eval_count`) incluem os que o servidor reaproveitou do cache. A duração é o tempo de parede da chamada, com o modelo já carregado pela chamada de verificação.

## Comparação entre os modelos aceitos

Textos distintos: 3. Assinaturas distintas: 3. A assinatura reúne o que o modelo declara (nomes, pinos, períodos, escala, regras e publicação) e ignora espaços, comentários e ordem.

Base da comparação: execução 1 (primeira execução aceita, na ordem). Nenhum modelo desta rodada foi adotado no artigo.

- Execução 2: difere em `rules.alarme: só no primeiro`; `rules.alerta_porta: só no segundo`; `rules.controla_ventilador: só no segundo`; `rules.ventilar: só no primeiro`.
- Execução 3: difere em `rules.alarma: só no segundo`; `rules.alarme: só no primeiro`.

Tamanhos na execução 1: modelo com 10 linhas e 381 caracteres; projeto gerado com 4 arquivos, 292 linhas e 10117 caracteres.

## Comparação com o modelo do artigo (`examples/estufa.node`)

- Execução 1: difere em `rules.alarmar: só no primeiro`; `rules.alarme: só no segundo`. Código gerado: igual, salvo comentários.
- Execução 2: difere em `rules.alarmar: só no primeiro`; `rules.alerta_porta: só no segundo`; `rules.controla_ventilador: só no segundo`; `rules.ventilar: só no primeiro`. Código gerado: igual, salvo comentários.
- Execução 3: difere em `rules.alarma: só no segundo`; `rules.alarmar: só no primeiro`. Código gerado: igual, salvo comentários.

Hashes e diffs do código gerado: `comparacao-do-codigo-gerado.txt`. Cópia do modelo do artigo: `modelo-do-artigo.node`.
