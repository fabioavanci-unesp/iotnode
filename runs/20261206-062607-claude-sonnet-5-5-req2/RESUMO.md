# Cenário com LLM: examples/requisito_estufa_2.txt

- Data: 2026-12-06T06:26:17-03:00
- Modelo pedido: `claude-sonnet-5-5`
- Forma de chamada: API Messages da Anthropic (POST /v1/messages) pelo SDK Python `anthropic`; uma mensagem de usuário com o prompt inteiro; sem prompt de sistema, sem ferramentas e sem histórico
- Parâmetros enviados: `model`, `max_tokens = 16000` e `messages`. Não enviados, valem os padrões do modelo: system, temperature, top_p, top_k, thinking, effort, fallbacks
- Laço: até 3 tentativas por execução (`requirement_to_model`)
- Prompt inicial: 3333 caracteres (`prompt.txt`)
- Ambiente: Python 3.12.10, anthropic 2.17.0, textX 4.4.0, Jinja2 3.1.6, Windows-11-10.0.26200-SP0

## Execuções

| Execução | Resultado | Tentativas | Tokens de entrada | Tokens de saída | Duração (s) | Modelo servido |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | aceito | 1 | 1695 | 180 | 2.11 | claude-sonnet-5-5 |
| 2 | aceito | 1 | 1695 | 180 | 1.91 | claude-sonnet-5-5 |
| 3 | aceito | 1 | 1695 | 178 | 2.05 | claude-sonnet-5-5 |

Aceitas: 3 de 3; na primeira tentativa: 3. Tokens somados: 5085 de entrada e 538 de saída.

A saída inclui os tokens de raciocínio do modelo quando ele os usa (veja `usage` em cada `execucao-N.json`).

## Comparação entre os modelos aceitos

Textos distintos: 2. Assinaturas distintas: 2. A assinatura reúne o que o modelo declara (nomes, pinos, períodos, escala, regras e publicação) e ignora espaços, comentários e ordem.

Modelo adotado: execução 1 (primeira execução aceita, na ordem).

- Execução 2: texto idêntico ao adotado.
- Execução 3: difere em `rules.resfriar: só no segundo`; `rules.ventilar: só no primeiro`.

Tamanhos do adotado: modelo com 10 linhas e 385 caracteres; projeto gerado com 4 arquivos, 292 linhas e 10117 caracteres.

## Comparação com o modelo anterior

O adotado difere de `examples/estufa.node` em: `rules.alarmar: só no primeiro`; `rules.alarme: só no segundo`.

```diff
--- anterior
+++ adotado
@@ -5,6 +5,6 @@
 actuator ventilador pin 26
 actuator sirene pin 25
 rule ventilar: ventilador on when temperatura > 30.0
-rule alarmar: sirene on when porta == 1
+rule alarme: sirene on when porta == 1.0
 publish temperatura, porta every 10 s qos 1
 }
```

Cópia do modelo anterior: `modelo-anterior.node`.
