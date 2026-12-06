# Comparação entre redações do requisito

Referência: o modelo do artigo, `examples/estufa.node`. A assinatura é o que o modelo declara (nó, tópico, sensores, atuadores, regras e publicação), sem depender de espaços, comentários ou ordem.

## Resumo por rodada

| Requisito | LLM | Prompt (car.) | Aceitas na 1ª tentativa | Textos distintos | Assinatura igual à do artigo | Igual, salvo nomes de regra | Código igual ao do artigo | Tokens de entrada | Tokens de saída | Duração (s) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `examples/requisito_estufa.txt` | `claude-sonnet-5-5` | 3431 | 3 de 3 | 1 | 0 de 3 | 3 de 3 | 3 de 3 | 1726 | 178 | 1.94 a 2.3 |
| `examples/requisito_estufa_2.txt` | `claude-sonnet-5-5` | 3333 | 3 de 3 | 2 | 0 de 3 | 3 de 3 | 3 de 3 | 1695 | 178 a 180 | 1.91 a 2.11 |
| `examples/requisito_estufa_3.txt` | `claude-sonnet-5-5` | 3322 | 3 de 3 | 2 | 1 de 3 | 3 de 3 | 3 de 3 | 1698 | 180 a 181 | 2.0 a 2.22 |
| `examples/requisito_estufa.txt` | `qwen3.5:35b-a3b` | 3431 | 3 de 3 | 3 | 0 de 3 | 2 de 3 | 2 de 3 | 1175 | 4736 a 6514 | 63.44 a 88.72 |
| `examples/requisito_estufa_2.txt` | `qwen3.5:35b-a3b` | 3333 | 2 de 3 | 3 | 0 de 3 | 1 de 3 | 1 de 3 | 1161 a 3849 | 5060 a 16434 | 67.45 a 226.0 |
| `examples/requisito_estufa_3.txt` | `qwen3.5:35b-a3b` | 3322 | 2 de 3 | 3 | 0 de 3 | 3 de 3 | 3 de 3 | 1160 a 2527 | 4265 a 11256 | 56.84 a 151.59 |

"Código igual" conta os projetos idênticos e os que só diferem em comentários.

## Por execução

| Rodada | Execução | Resultado | Tentativas | Texto (SHA-256) | Diferenças frente ao artigo | Código gerado |
| --- | --- | --- | --- | --- | --- | --- |
| `20261206-062607-claude-sonnet-5-5-req1` | 1 | aceito | 1 | `19a661eb548c87b4` | rules.alarmar: só no primeiro; rules.alarme: só no segundo | igual, salvo comentários |
| `20261206-062607-claude-sonnet-5-5-req1` | 2 | aceito | 1 | `19a661eb548c87b4` | rules.alarmar: só no primeiro; rules.alarme: só no segundo | igual, salvo comentários |
| `20261206-062607-claude-sonnet-5-5-req1` | 3 | aceito | 1 | `19a661eb548c87b4` | rules.alarmar: só no primeiro; rules.alarme: só no segundo | igual, salvo comentários |
| `20261206-062607-claude-sonnet-5-5-req2` | 1 | aceito | 1 | `4ea2154c3b175cc8` | rules.alarmar: só no primeiro; rules.alarme: só no segundo | igual, salvo comentários |
| `20261206-062607-claude-sonnet-5-5-req2` | 2 | aceito | 1 | `4ea2154c3b175cc8` | rules.alarmar: só no primeiro; rules.alarme: só no segundo | igual, salvo comentários |
| `20261206-062607-claude-sonnet-5-5-req2` | 3 | aceito | 1 | `7eb9290d727474fb` | rules.alarmar: só no primeiro; rules.alarme: só no segundo; rules.resfriar: só no segundo; rules.ventilar: só no primeiro | igual, salvo comentários |
| `20261206-062607-claude-sonnet-5-5-req3` | 1 | aceito | 1 | `5cf163fce61543a0` | nenhuma | igual, salvo comentários |
| `20261206-062607-claude-sonnet-5-5-req3` | 2 | aceito | 1 | `4ea2154c3b175cc8` | rules.alarmar: só no primeiro; rules.alarme: só no segundo | igual, salvo comentários |
| `20261206-062607-claude-sonnet-5-5-req3` | 3 | aceito | 1 | `4ea2154c3b175cc8` | rules.alarmar: só no primeiro; rules.alarme: só no segundo | igual, salvo comentários |
| `20261206-062607-qwen3.5-35b-a3b-req1` | 1 | aceito | 1 | `f083ca20206c2190` | rules.alarmar: só no primeiro; rules.ligar_sirene: só no segundo; rules.ligar_ventilador: só no segundo; rules.ventilar: só no primeiro | igual, salvo comentários |
| `20261206-062607-qwen3.5-35b-a3b-req1` | 2 | aceito | 1 | `e59ef88b1426c019` | rules.alarmar: só no primeiro; rules.porta_aberta: só no segundo; rules.vent_on: só no segundo; rules.ventilar: só no primeiro | igual, salvo comentários |
| `20261206-062607-qwen3.5-35b-a3b-req1` | 3 | aceito | 1 | `c00461bf96330f83` | node: 'estufa_01' != 'estufa'; rules.alarmar: só no primeiro; rules.ligar_sirene: só no segundo; rules.ligar_ventilador: só no segundo; rules.ventilar: só no primeiro | difere fora dos comentários |
| `20261206-062607-qwen3.5-35b-a3b-req2` | 1 | aceito | 3 | `dff2e0b04be9fab1` | actuators.vent: só no segundo; actuators.ventilador: só no primeiro; publish.sensors: ['temperatura', 'porta'] != ['temp', 'porta']; rules.alarmar: só no primeiro; rules.liga_vent: só no segundo; rules.toca_sirene: só no segundo; rules.ventilar: só no primeiro; sensors.temp: só no segundo; sensors.temperatura: só no primeiro | difere fora dos comentários |
| `20261206-062607-qwen3.5-35b-a3b-req2` | 2 | aceito | 1 | `f083ca20206c2190` | rules.alarmar: só no primeiro; rules.ligar_sirene: só no segundo; rules.ligar_ventilador: só no segundo; rules.ventilar: só no primeiro | igual, salvo comentários |
| `20261206-062607-qwen3.5-35b-a3b-req2` | 3 | aceito | 1 | `cdf41ebf4c7b9779` | publish.sensors: ['temperatura', 'porta'] != ['temp', 'porta']; rules.alarmar: só no primeiro; rules.ligar_ventilador: só no segundo; rules.tocar_sirene: só no segundo; rules.ventilar: só no primeiro; sensors.temp: só no segundo; sensors.temperatura: só no primeiro | difere fora dos comentários |
| `20261206-062607-qwen3.5-35b-a3b-req3` | 1 | aceito | 1 | `106293ff04120f51` | rules.alarmar: só no primeiro; rules.alarme: só no segundo | igual, salvo comentários |
| `20261206-062607-qwen3.5-35b-a3b-req3` | 2 | aceito | 2 | `ecf074bc1ac77ed6` | rules.alarmar: só no primeiro; rules.alerta_porta: só no segundo; rules.controla_ventilador: só no segundo; rules.ventilar: só no primeiro | igual, salvo comentários |
| `20261206-062607-qwen3.5-35b-a3b-req3` | 3 | aceito | 1 | `101aab9906e22743` | rules.alarma: só no segundo; rules.alarmar: só no primeiro | igual, salvo comentários |

## Textos distintos (12)

`4ea2154c3b175cc8`, em 4 execuções: 20261206-062607-claude-sonnet-5-5-req2 #1, 20261206-062607-claude-sonnet-5-5-req2 #2, 20261206-062607-claude-sonnet-5-5-req3 #2, 20261206-062607-claude-sonnet-5-5-req3 #3

```
node estufa_01 {
    mqtt topic "estufa/01"

    sensor temperatura analog pin 32 every 5 s scale 0.0806 offset -50.0 unit "°C"
    sensor porta digital pin 27 every 1 s pullup

    actuator ventilador pin 26
    actuator sirene pin 25

    rule ventilar: ventilador on when temperatura > 30.0
    rule alarme: sirene on when porta == 1.0

    publish temperatura, porta every 10 s qos 1
}
```

`19a661eb548c87b4`, em 3 execuções: 20261206-062607-claude-sonnet-5-5-req1 #1, 20261206-062607-claude-sonnet-5-5-req1 #2, 20261206-062607-claude-sonnet-5-5-req1 #3

```
node estufa_01 {
    mqtt topic "estufa/01"

    sensor temperatura analog pin 32 every 5 s scale 0.0806 offset -50.0 unit "°C"
    sensor porta digital pin 27 every 1 s pullup

    actuator ventilador pin 26
    actuator sirene pin 25

    rule ventilar: ventilador on when temperatura > 30.0
    rule alarme: sirene on when porta == 1

    publish temperatura, porta every 10 s qos 1
}
```

`f083ca20206c2190`, em 2 execuções: 20261206-062607-qwen3.5-35b-a3b-req1 #1, 20261206-062607-qwen3.5-35b-a3b-req2 #2

```
node estufa_01 {
    mqtt topic "estufa/01"

    sensor temperatura analog pin 32 every 5 s scale 0.0806 offset -50 unit "°C"
    sensor porta digital pin 27 every 1 s pullup

    actuator ventilador pin 26
    actuator sirene pin 25

    rule ligar_ventilador: ventilador on when temperatura > 30.0
    rule ligar_sirene: sirene on when porta == 1

    publish temperatura, porta every 10 s qos 1
}
```

`7eb9290d727474fb`, em 1 execuções: 20261206-062607-claude-sonnet-5-5-req2 #3

```
node estufa_01 {
    mqtt topic "estufa/01"

    sensor temperatura analog pin 32 every 5 s scale 0.0806 offset -50.0 unit "°C"
    sensor porta digital pin 27 every 1 s pullup

    actuator ventilador pin 26
    actuator sirene pin 25

    rule resfriar: ventilador on when temperatura > 30.0
    rule alarme: sirene on when porta == 1

    publish temperatura, porta every 10 s qos 1
}
```

`5cf163fce61543a0`, em 1 execuções: 20261206-062607-claude-sonnet-5-5-req3 #1

```
node estufa_01 {
    mqtt topic "estufa/01"

    sensor temperatura analog pin 32 every 5 s scale 0.0806 offset -50.0 unit "°C"
    sensor porta digital pin 27 every 1 s pullup

    actuator ventilador pin 26
    actuator sirene pin 25

    rule ventilar: ventilador on when temperatura > 30.0
    rule alarmar: sirene on when porta == 1.0

    publish temperatura, porta every 10 s qos 1
}
```

`e59ef88b1426c019`, em 1 execuções: 20261206-062607-qwen3.5-35b-a3b-req1 #2

```
node estufa_01 {
    mqtt topic "estufa/01"

    sensor temperatura analog pin 32 every 5 s scale 0.0806 offset -50 unit "°C"
    sensor porta digital pin 27 every 1 s pullup

    actuator ventilador pin 26
    actuator sirene pin 25

    rule vent_on: ventilador on when temperatura > 30.0
    rule porta_aberta: sirene on when porta == 1.0

    publish temperatura, porta every 10 s qos 1
}
```

`c00461bf96330f83`, em 1 execuções: 20261206-062607-qwen3.5-35b-a3b-req1 #3

```
node estufa {
    mqtt topic "estufa/01"

    sensor temperatura analog pin 32 every 5 s scale 0.0806 offset -50 unit "°C"
    sensor porta digital pin 27 every 1 s pullup

    actuator ventilador pin 26
    actuator sirene pin 25

    rule ligar_ventilador: ventilador on when temperatura > 30.0
    rule ligar_sirene: sirene on when porta == 1

    publish temperatura, porta every 10 s qos 1
}
```

`dff2e0b04be9fab1`, em 1 execuções: 20261206-062607-qwen3.5-35b-a3b-req2 #1

```
node estufa_01 {
    mqtt topic "estufa/01"

    sensor temp analog pin 32 every 5 s scale 0.0806 offset -50 unit "°C"
    sensor porta digital pin 27 every 1 s pullup

    actuator vent pin 26
    actuator sirene pin 25

    rule liga_vent: vent on when temp > 30.0
    rule toca_sirene: sirene on when porta == 1

    publish temp, porta every 10 s qos 1
}
```

`cdf41ebf4c7b9779`, em 1 execuções: 20261206-062607-qwen3.5-35b-a3b-req2 #3

```
node estufa_01 {
    mqtt topic "estufa/01"

    sensor temp analog pin 32 every 5 s scale 0.0806 offset -50 unit "°C"
    sensor porta digital pin 27 every 1 s pullup

    actuator ventilador pin 26
    actuator sirene pin 25

    rule ligar_ventilador: ventilador on when temp > 30.0
    rule tocar_sirene: sirene on when porta == 1.0

    publish temp, porta every 10 s qos 1
}
```

`106293ff04120f51`, em 1 execuções: 20261206-062607-qwen3.5-35b-a3b-req3 #1

```
node estufa_01 {
    mqtt topic "estufa/01"

    sensor temperatura analog pin 32 every 5 s scale 0.0806 offset -50 unit "°C"
    sensor porta digital pin 27 every 1 s pullup

    actuator ventilador pin 26
    actuator sirene pin 25

    rule ventilar: ventilador on when temperatura > 30.0
    rule alarme: sirene on when porta == 1

    publish temperatura, porta every 10 s qos 1
}
```

`ecf074bc1ac77ed6`, em 1 execuções: 20261206-062607-qwen3.5-35b-a3b-req3 #2

```
node estufa_01 {
    mqtt topic "estufa/01"

    sensor temperatura analog pin 32 every 5 s scale 0.0806 offset -50 unit "°C"
    sensor porta digital pin 27 every 1 s pullup

    actuator ventilador pin 26
    actuator sirene pin 25

    rule controla_ventilador: ventilador on when temperatura > 30.0
    rule alerta_porta: sirene on when porta == 1

    publish temperatura, porta every 10 s qos 1
}
```

`101aab9906e22743`, em 1 execuções: 20261206-062607-qwen3.5-35b-a3b-req3 #3

```
node estufa_01 {
    mqtt topic "estufa/01"

    sensor temperatura analog pin 32 every 5 s scale 0.0806 offset -50.0 unit "°C"
    sensor porta digital pin 27 every 1 s pullup

    actuator ventilador pin 26
    actuator sirene pin 25

    rule ventilar: ventilador on when temperatura > 30.0
    rule alarma: sirene on when porta == 1

    publish temperatura, porta every 10 s qos 1
}
```

Limites: poucas execuções de um cenário mostram o comportamento neste cenário; não são taxa de acerto. Tokens e tempos de LLMs diferentes não se comparam um a um.
