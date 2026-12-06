# Cenário com LLM: examples/requisito_estufa.txt

- Data: 2026-12-04T10:09:29+02:00
- Modelo pedido: `claude-sonnet-5-5`
- Forma de chamada: API Messages da Anthropic (POST /v1/messages) pelo SDK Python `anthropic`; uma mensagem de usuário com o prompt inteiro; sem prompt de sistema, sem ferramentas e sem histórico
- Parâmetros enviados: `model`, `max_tokens = 16000` e `messages`. Não enviados, valem os padrões do modelo: system, temperature, top_p, top_k, thinking, effort, fallbacks
- Laço: até 3 tentativas por execução (`requirement_to_model`)
- Prompt inicial: 3431 caracteres (`prompt.txt`)
- Ambiente: Python 3.12.10, anthropic 2.17.0, textX 4.4.0, Jinja2 3.1.6, Windows-11-10.0.26300-SP0

## Execuções

| Execução | Resultado | Tentativas | Tokens de entrada | Tokens de saída | Duração (s) | Modelo servido |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | aceito | 1 | 1726 | 179 | 1.92 | claude-sonnet-5-5 |
| 2 | aceito | 1 | 1726 | 178 | 1.84 | claude-sonnet-5-5 |
| 3 | aceito | 1 | 1726 | 179 | 1.83 | claude-sonnet-5-5 |
| 4 | aceito | 1 | 1726 | 178 | 1.78 | claude-sonnet-5-5 |
| 5 | aceito | 1 | 1726 | 178 | 2.55 | claude-sonnet-5-5 |

Aceitas: 5 de 5; na primeira tentativa: 5. Tokens somados: 8630 de entrada e 892 de saída.

A saída inclui os tokens de raciocínio do modelo quando ele os usa (veja `usage` em cada `execucao-N.json`).

## Comparação entre os modelos aceitos

Textos distintos: 3. Assinaturas distintas: 3. A assinatura reúne o que o modelo declara (nomes, pinos, períodos, escala, regras e publicação) e ignora espaços, comentários e ordem.

Modelo adotado: execução 1 (primeira execução aceita, na ordem).

- Execução 2: difere em `rules.alarmar: só no primeiro`; `rules.alarme: só no segundo`; `rules.resfriar: só no segundo`; `rules.ventilar: só no primeiro`.
- Execução 3: texto idêntico ao adotado.
- Execução 4: difere em `rules.alarmar: só no primeiro`; `rules.alarme: só no segundo`; `rules.resfriar: só no segundo`; `rules.ventilar: só no primeiro`.
- Execução 5: difere em `rules.alarmar: só no primeiro`; `rules.alarme: só no segundo`.

Tamanhos do adotado: modelo com 10 linhas e 384 caracteres; projeto gerado com 4 arquivos, 292 linhas e 10118 caracteres.

## Comparação com o modelo anterior

O adotado difere de `examples/estufa.node` em: `node: 'estufa01' != 'estufa_01'`; `rules.alarmar: só no segundo`; `rules.porta_aberta: só no primeiro`; `sensors.temperatura.unit: 'C' != '°C'`.

```diff
--- anterior
+++ adotado
@@ -1,10 +1,10 @@
-node estufa01 {
+node estufa_01 {
 mqtt topic "estufa/01"
-sensor temperatura analog pin 32 every 5 s scale 0.0806 offset -50.0 unit "C"
+sensor temperatura analog pin 32 every 5 s scale 0.0806 offset -50.0 unit "°C"
 sensor porta digital pin 27 every 1 s pullup
 actuator ventilador pin 26
 actuator sirene pin 25
 rule ventilar: ventilador on when temperatura > 30.0
-rule porta_aberta: sirene on when porta == 1
+rule alarmar: sirene on when porta == 1
 publish temperatura, porta every 10 s qos 1
 }
```

Cópia do modelo anterior: `modelo-anterior.node`.
