# Comparação: Claude Sonnet 5.5 (API) e Qwen local (Ollama)

- Rodada de referência: `runs/20261206-062607-claude-sonnet-5-5-req2/` (2026-12-06T06:26:17-03:00)
- Rodada local: `runs/20261206-062607-qwen3.5-35b-a3b-req2/` (2026-12-06T06:31:05-03:00)
- Requisito: `examples/requisito_estufa_2.txt`. Prompt idêntico ao da rodada de referência: sim
- Mesmo laço (`requirement_to_model`), mesma validação e mesmos templates nas duas rodadas

| | claude-sonnet-5-5 | qwen3.5:35b-a3b |
| --- | --- | --- |
| Onde roda | API da Anthropic | Ollama 0.40.16, nesta máquina |
| Modelo | `claude-sonnet-5-5` | `qwen3.5:35b-a3b` (34.7B, Q4_K_M) |
| Prompt inicial (caracteres) | 3333 | 3333 |
| Teto de saída | `max_tokens = 16000` | `num_predict = 16000` |
| Tentativas permitidas por execução | 3 | 3 |
| Execuções | 3 | 3 |
| Aceitas | 3 | 3 |
| Aceitas na primeira tentativa | 3 | 2 |
| Chamadas à LLM, somadas | 3 | 5 |
| Tokens de entrada por execução | 1695 | 1161 a 3849 |
| Tokens de saída por execução | 178 a 180 | 5060 a 16434 |
| Tokens de saída, somados | 538 | 29286 |
| Raciocínio | 0 tokens (`usage`) | 15807 a 54830 caracteres por execução |
| Duração por execução (s) | 1.91 a 2.11 | 67.45 a 226.0 |
| Textos distintos entre os aceitos | 2 | 3 |
| Assinaturas distintas entre os aceitos | 2 | 3 |

## Modelos desta rodada frente ao modelo do artigo (`examples/estufa.node`)

- Execução 1: difere em `actuators.vent: só no segundo`; `actuators.ventilador: só no primeiro`; `publish.sensors: ['temperatura', 'porta'] != ['temp', 'porta']`; `rules.alarmar: só no primeiro`; `rules.liga_vent: só no segundo`; `rules.toca_sirene: só no segundo`; `rules.ventilar: só no primeiro`; `sensors.temp: só no segundo`; `sensors.temperatura: só no primeiro`. Código gerado: difere fora dos comentários.
- Execução 2: difere em `rules.alarmar: só no primeiro`; `rules.ligar_sirene: só no segundo`; `rules.ligar_ventilador: só no segundo`; `rules.ventilar: só no primeiro`. Código gerado: igual, salvo comentários.
- Execução 3: difere em `publish.sensors: ['temperatura', 'porta'] != ['temp', 'porta']`; `rules.alarmar: só no primeiro`; `rules.ligar_ventilador: só no segundo`; `rules.tocar_sirene: só no segundo`; `rules.ventilar: só no primeiro`; `sensors.temp: só no segundo`; `sensors.temperatura: só no primeiro`. Código gerado: difere fora dos comentários.

## Como ler

- São cinco execuções de um requisito com cada LLM. Mostram o comportamento neste cenário; não são taxa de acerto.
- Os tokens não são comparáveis um a um: cada modelo tem o seu tokenizador. No Qwen, a saída soma raciocínio e resposta.
- A duração não compara os modelos: uma rodada usa a API e a outra o hardware desta máquina (parte do modelo roda na CPU).
- Os parâmetros de amostragem ficaram no padrão de cada modelo e são diferentes entre eles.
- O modelo adotado no artigo não mudou. Esta rodada só compara.
