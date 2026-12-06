# Compilação do projeto gerado (cenário da estufa)

- Data: 2026-12-04, das 10:12:44 às 10:21:05 (+02:00)
- Projeto: os quatro arquivos de `out/estufa01`, gerados de `examples/estufa.node`
  (modelo da execução 1 de `runs/20261204-100929-claude-sonnet-5-5`). A cópia compilada
  foi conferida byte a byte com `out/estufa01`.
- Ambiente: ESP-IDF v5.5.5; xtensa-esp-elf-gcc 14.2.0 (crosstool-NG esp-14.2.0_20260121);
  CMake 3.30.2; Ninja 1.12.1; Python 3.12.10; Windows 11.
- Configuração: a padrão de `idf.py set-target esp32` (flash de 2 MB, partição única de
  aplicação de 1 MB). SSID, senha e URI do broker ficaram com os valores de exemplo do
  `Kconfig.projbuild`. Não houve `menuconfig`.
- Pasta de build: fora do OneDrive, em caminho curto, porque o Windows desta máquina
  limita caminhos a 260 caracteres.

## Comandos e resultado

| Comando | Saída | Duração | Log |
| --- | --- | --- | --- |
| `idf.py set-target esp32` | 0 | 81 s | `01-set-target.log` |
| `idf.py build` | 0 | 401 s | `02-build.log` |
| `idf.py size` | 0 | | `03-size.log` |

- O build teve 1.027 passos e terminou com "Project build complete".
- Nenhuma linha com `warning:` ou `error:` nos logs. O `main.c` gerado foi compilado no
  passo 1017.
- `estufa_01.bin`: 892.336 bytes (0xd9db0); sobram 15% da partição de 1 MB.
  SHA-256: `5eff7e840cb7e28dba99c469f53be9328e80c0fcda20b32216b1493e1458ab2a`.
- `bootloader.bin`: 26.128 bytes.
- Uso de memória (`idf.py size`): código em flash 651.210 bytes; dados em flash 125.204;
  IRAM 98.555; DRAM 36.024.

## O que isto não mostra

O firmware não foi gravado nem executado em placa. A compilação mostra que o código
gerado é aceito pelo compilador e pelo ligador do ESP-IDF; não mostra que o nó lê os
sensores, aplica as regras ou publica por MQTT.
