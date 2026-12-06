# Comparação: Claude Sonnet 5.5 (API) e Qwen local (Ollama)

- Rodada de referência: `runs/20261204-100929-claude-sonnet-5-5/` (2026-12-04T10:09:29+02:00)
- Rodada local: `runs/20261204-082534-qwen3.5-35b-a3b/` (2026-12-04T08:25:39-03:00)
- Requisito: `examples/requisito_estufa.txt`. Prompt idêntico ao da rodada de referência: sim
- Mesmo laço (`requirement_to_model`), mesmo portão e mesmos templates nas duas rodadas

| | claude-sonnet-5-5 | qwen3.5:35b-a3b |
| --- | --- | --- |
| Onde roda | API da Anthropic | Ollama 0.40.16, nesta máquina |
| Modelo | `claude-sonnet-5-5` | `qwen3.5:35b-a3b` (34.7B, Q4_K_M) |
| Prompt inicial (caracteres) | 3431 | 3431 |
| Teto de saída | `max_tokens = 16000` | `num_predict = 16000` |
| Tentativas permitidas por execução | 3 | 3 |
| Execuções | 5 | 5 |
| Aceitas | 5 | 5 |
| Aceitas na primeira tentativa | 5 | 5 |
| Chamadas à LLM, somadas | 5 | 5 |
| Tokens de entrada por execução | 1726 | 1175 |
| Tokens de saída por execução | 178 a 179 | 5283 a 7021 |
| Tokens de saída, somados | 892 | 29836 |
| Raciocínio | 0 tokens (`usage`) | 16256 a 21979 caracteres por execução |
| Duração por execução (s) | 1.78 a 2.55 | 75.55 a 97.34 |
| Textos distintos entre os aceitos | 3 | 5 |
| Assinaturas distintas entre os aceitos | 3 | 5 |

## Modelos desta rodada frente ao modelo do artigo (`examples/estufa.node`)

- Execução 1: difere em `node: 'estufa_01' != 'estufa'`; `rules.alarmar: só no primeiro`; `rules.ligar_ventilador: só no segundo`; `rules.tocar_sirene: só no segundo`; `rules.ventilar: só no primeiro`. Código gerado: difere fora dos comentários.
- Execução 2: difere em `rules.alarmar: só no primeiro`; `rules.ativar_sirene: só no segundo`; `rules.ligar_ventilador: só no segundo`; `rules.ventilar: só no primeiro`. Código gerado: igual, salvo comentários.
- Execução 3: difere em `rules.alarmar: só no primeiro`; `rules.ligar_ventilador: só no segundo`; `rules.tocar_sirene: só no segundo`; `rules.ventilar: só no primeiro`. Código gerado: igual, salvo comentários.
- Execução 4: difere em `rules.alarmar: só no primeiro`; `rules.liga_ventilador: só no segundo`; `rules.toca_sirene: só no segundo`; `rules.ventilar: só no primeiro`. Código gerado: igual, salvo comentários.
- Execução 5: difere em `rules.alarmar: só no primeiro`; `rules.ligar_sirene: só no segundo`; `rules.ligar_ventilador: só no segundo`; `rules.ventilar: só no primeiro`. Código gerado: igual, salvo comentários.

## Como ler

- São cinco execuções de um requisito com cada LLM. Mostram o comportamento neste cenário; não são taxa de acerto.
- Os tokens não são comparáveis um a um: cada modelo tem o seu tokenizador. No Qwen, a saída soma raciocínio e resposta.
- A duração não compara os modelos: uma rodada usa a API e a outra o hardware desta máquina (parte do modelo roda na CPU).
- Os parâmetros de amostragem ficaram no padrão de cada modelo e são diferentes entre eles.
- O modelo adotado no artigo não mudou. Esta rodada só compara.
