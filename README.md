# Infraestrutura de Monitoramento Remoto de Temperatura e Umidade

Projeto da disciplina **Microcontroladores e Sistemas Embarcados**, do curso de **Engenharia de Computação da UFCIRJ**. A infraestrutura reúne leituras de sensores DHT11 conectados a placas ESP em redes distintas, armazena os dados em um Raspberry Pi e permite acompanhá-los pelo Grafana.

**[Ler o relatório](infraestrutura-monitoramento-temperatura-umidade.pdf)** · **[Consultar o código LaTeX](documentacao/Proposta.tex)** · **[Abrir o firmware de referência](documentacao/codigos/firmware_esp8266.ino)**

## Visão geral

| Componente | Função no projeto |
| :-- | :-- |
| ESP e DHT11 | Medir temperatura e umidade e publicar mensagens JSON. |
| HiveMQ | Encaminhar as mensagens MQTT entre redes diferentes. |
| Telegraf | Receber e interpretar as mensagens; escrever os campos no banco. |
| InfluxDB 2 | Armazenar as séries temporais no HD externo do Raspberry Pi. |
| Grafana | Consultar o banco e apresentar gráficos e indicadores. |
| Docker Compose | Organizar a execução, as redes e os volumes dos serviços. |
| Tailscale | Permitir acesso remoto autorizado ao servidor e aos painéis. |

```mermaid
flowchart LR
    ESP[ESP + DHT11] -->|Wi-Fi e MQTT| MQTT[HiveMQ]
    MQTT -->|Assinatura MQTT| T[Telegraf]
    subgraph PI[Raspberry Pi / Docker]
        T -->|Escrita| I[InfluxDB]
        I <-->|Consulta Flux| G[Grafana]
    end
    I --> HD[HD externo]
    U[Usuários autorizados] <-->|Tailscale| G
```

Os sensores publicam pela Internet e **não precisam do Tailscale**. Essa rede virtual é utilizada pelos computadores que acessam o Raspberry Pi. No firmware de referência, o intervalo nominal entre leituras é de cinco segundos quando há conexão.

## Organização do repositório

| Caminho | Conteúdo e finalidade |
| :-- | :-- |
| `infraestrutura-monitoramento-temperatura-umidade.pdf` | Relatório compilado para leitura e entrega. |
| `documentacao/` | Projeto LaTeX completo, com a estrutura interna do modelo do professor. |
| `documentacao/Proposta.tex` | Documento principal; inclui as seções, os apêndices e a bibliografia. |
| `documentacao/figuras/` | Fotografias, arquitetura, mapa e os seis gráficos utilizados no relatório. |
| `documentacao/tabelas/` | Tabelas de estatísticas incluídas no documento. |
| `documentacao/codigos/` | Firmware e configurações apresentados nos apêndices, com credenciais substituídas por marcadores. |
| `dados/` | Exportação original comprimida, consulta Flux, manifesto de integridade e tabelas de referência. |
| `analise/` | Processamento numérico, auditoria dos registros e geração dos gráficos. |
| `Makefile` | Comandos para compilar o relatório e gerar o pacote do Overleaf. |
| `compilacao/` | Saídas locais da análise e arquivos temporários de compilação; não versionados. |
| `distribuicao/` | Pacote ZIP gerado para o Overleaf; não versionado. |

Os nomes internos `Proposta.tex`, `section*.tex` e `appen*.tex` foram preservados para facilitar a substituição dos arquivos no projeto do professor. Os códigos dos apêndices também são os arquivos de referência do projeto, evitando cópias divergentes.

## Enviar leituras de um sensor

### 1. Preparar a placa e o ambiente

O [firmware fornecido](documentacao/codigos/firmware_esp8266.ino) corresponde ao **NodeMCU 1.0 com ESP8266**, usando **DHT11 no pino D4, equivalente ao GPIO2**. A conexão elétrica deve respeitar a identificação dos terminais do módulo efetivamente utilizado.

No Arduino IDE, instale o suporte à placa ESP8266 e as bibliotecas PubSubClient, DHT sensor library e Adafruit Unified Sensor. O ambiente registrado no relatório utilizou núcleo ESP8266 3.1.2, PubSubClient 2.8, DHT sensor library 1.4.7 e Adafruit Unified Sensor 1.1.15.

> ![Observação:](assets/avisos/observacao.svg)
> O exemplo é específico para ESP8266. Para ESP32 ou outra placa, adapte o suporte, a biblioteca de Wi-Fi, a pinagem e a geração do identificador. Preserve o formato da mensagem e um `sensor_id` único e estável.

### 2. Configurar e gravar o firmware

1. Abra `documentacao/codigos/firmware_esp8266.ino`. Caso a IDE solicite uma pasta com o mesmo nome do sketch, aceite e trabalhe nessa cópia local.
2. Substitua `NOME_DO_SEU_WIFI` e `SENHA_DO_SEU_WIFI`. Confira `DHTPIN` e `DHTTYPE` conforme a montagem.
3. Selecione a placa e a porta serial e envie o programa.
4. Abra o Monitor Serial em **115200 baud**. Confira a conexão Wi-Fi, a conexão MQTT, o `sensor_id` gerado e as mensagens publicadas.
5. Mantenha a placa alimentada. A IDE e o navegador podem ser fechados; se a alimentação vier do notebook, verifique seu comportamento ao suspender ou fechar a tampa.

### 3. Manter o contrato MQTT

| Parâmetro | Valor utilizado |
| :-- | :-- |
| Servidor | `broker.hivemq.com` |
| Porta TCP dos sensores e do Telegraf | `1883` |
| Tópico | `grupo_microcontroladores_2026.1/sensores` |
| Autenticação no broker público | Sem usuário e senha. |
| Identificação | `sensor_id`, como texto. |
| Medições | `temperatura` e `umidade`, como números. |

Exemplo de mensagem:

```json
{"sensor_id":"ESP8266-DHT11-350D9D","temperatura":25.4,"umidade":73.0}
```

Para conferir a recepção no [cliente WebSocket do HiveMQ](https://www.hivemq.com/demos/websocket-client/), use o mesmo servidor, porta **8884**, SSL ativado e nenhum usuário ou senha. Conecte e adicione uma assinatura para o tópico do projeto.

> ![Atenção:](assets/avisos/atencao.svg)
> As mensagens no broker público não têm autenticação e podem ser lidas por terceiros. O projeto usa QoS 0 e não mantém uma fila persistente para recuperar leituras após interrupções. Não publique credenciais nem dados pessoais. Uma implantação privada requer autenticação e TLS nos sensores e no consumidor.

## Retomar a instalação existente

Este procedimento se aplica ao Raspberry Pi já configurado. As credenciais e os volumes existentes devem ser preservados.

### 1. Conferir alimentação, rede e armazenamento

Conecte o HD antes de energizar o Raspberry Pi. Confirme uma conexão Ethernet funcional ou um perfil Wi-Fi persistente para a rede atual. Os serviços em segundo plano não exigem login no monitor local.

Acesse o terminal do Raspberry Pi por SSH, usando seu endereço atual na rede local ou no Tailscale:

```bash
ssh iot@<IP_DO_RASPBERRY>
```

Confira o armazenamento:

```bash
lsblk -f
findmnt /mnt/hd-externo-500GB
df -hT /mnt/hd-externo-500GB
```

> ![Cuidado:](assets/avisos/cuidado.svg)
> Confirme que o caminho corresponde ao HD externo, não ao diretório homônimo no cartão microSD. Se o volume não estiver montado, resolva isso antes de iniciar o banco. O Apêndice C registra o UUID e as opções usados; outro HD terá UUID próprio. Não formate nem reinicialize o volume existente.

O Raspberry Pi 4 Model B dispõe de Wi-Fi integrado; nesta instalação, foi utilizado o adaptador USB TP-Link identificado como `wlan1`. Em outra montagem, confira o nome da interface com `nmcli device status` antes de configurar a rede.

### 2. Iniciar e verificar os serviços

```bash
sudo systemctl start docker
docker compose -f /home/iot/compose.yaml up -d
docker compose -f /home/iot/compose.yaml ps
docker logs --tail 50 telegraf-mqtt
curl -fsS http://127.0.0.1:8086/health
curl -fsS http://127.0.0.1:3000/api/health
```

> ![Importante:](assets/avisos/importante.svg)
> `restart: unless-stopped` mantém parados os contêineres encerrados explicitamente. `docker compose up -d` os inicia novamente, mas não corrige falhas no HD, ausência de montagem ou credenciais Wi-Fi inválidas.

### 3. Confirmar a chegada das leituras

Energize um sensor e confira uma mensagem no HiveMQ. No InfluxDB, execute a consulta abaixo para verificar os campos recentes por identificador:

```flux
from(bucket: "my-bucket")
  |> range(start: -10m)
  |> filter(fn: (r) => r._measurement == "leituras")
  |> filter(fn: (r) =>
      r._field == "temperatura" or r._field == "umidade")
  |> last()
  |> keep(columns: ["_time", "_field", "_value", "sensor_id"])
```

Confirme temperatura e umidade recentes para o ID esperado. Só então conecte os demais nós. Um contêiner ativo, isoladamente, não comprova a recepção de dados.

### 4. Acessar o Grafana

No computador de visualização, conecte o Tailscale à rede autorizada pelo professor e abra:

```text
http://<IP_TAILSCALE_DO_RASPBERRY>:3000
```

Entre com as credenciais existentes do Grafana. O professor administra os convites e as permissões do Tailscale. A autorização nessa rede e o login no Grafana são controles distintos; o acesso aos painéis também não implica autorização de SSH.

## Preparar outra instalação ou uma nova coleta

Os arquivos [Compose](documentacao/codigos/compose-monitoramento.yaml) e [Telegraf](documentacao/codigos/telegraf.conf) são referências de configuração. Para outra instalação:

1. Prepare Linux, Docker Engine e Docker Compose; configure a rede e a montagem persistente do HD.
2. Trabalhe com cópias locais das configurações. Preencha as credenciais e ajuste os caminhos do armazenamento e do arquivo Telegraf. Na instalação documentada, esses arquivos estão em `/home/iot/compose.yaml` e `/home/iot/etc/telegraf.conf`.
3. Configure organização, bucket e token do InfluxDB de forma consistente com a saída do Telegraf. Variáveis de inicialização do banco não redefinem um volume já inicializado.
4. Configure no Grafana uma fonte InfluxDB com Flux, a organização, o bucket e uma credencial de consulta. Na rede Docker compartilhada, o endereço do banco é `http://influxdb:8086`.
5. Crie painéis para a medida `leituras`, campos `temperatura` e `umidade`, agrupando ou filtrando pela tag `sensor_id`.
6. Execute a verificação de recepção descrita anteriormente antes de iniciar a campanha.

As versões registradas foram InfluxDB 2.7.12, Telegraf 1.31.3 e Grafana 13.0.2. O Compose inclui a tag `latest`; fixe as versões ao reconstruir o ambiente. Os painéis existentes permanecem no volume do Grafana e não estão exportados neste repositório.

Para uma nova campanha, defina a janela temporal e preserve os dados anteriores. Use [`dados/consulta.flux`](dados/consulta.flux) como referência de exportação, ajustando início e fim. Registre mudanças de dispositivo e posicionamento, mantendo a associação correta dos IDs.

## Dados e reprodução da análise

A coleta documentada compreende **26 de novembro de 2026, às 17h, até 1 de dezembro de 2026, às 17h (UTC−3)**: **120 horas, ou cinco dias completos**, com limite final exclusivo.

| Indicador | Valor |
| :-- | --: |
| IDs associados | 4 |
| Valores numéricos na exportação | 621.129 |
| Pares completos de temperatura e umidade | 310.304 |
| Instantes com apenas um campo nos IDs associados | 520 |
| Registro sem identificação associável | 1 |

Os sufixos usados na apresentação são `12CFA4`, `350D9D`, `DD4CD5` e `4854A7`; o processamento conserva os identificadores completos.

- `dados/leituras.csv.gz` contém o CSV original do InfluxDB, comprimido sem perda. O SHA-256 do conteúdo descomprimido consta em `dados/manifesto.json`.
- `dados/tabelas/` contém resultados de referência para conferir a reprodução.
- A cobertura representa minutos com ao menos um par completo. Não equivale ao tempo elétrico ligado ou à taxa de entrega MQTT.
- Sete pares com umidade zero e temperatura maior ou igual a zero e menor que 1 °C foram excluídos somente das tabelas descritivas, recalculando N e todos os indicadores. Os registros originais, as curvas horárias e a cobertura os preservam. A causa dessas ocorrências não foi determinada.
- Ausências não são interpoladas nem substituídas por zero.

### Executar a análise

Requisitos: **Python 3.12 ou superior** e as dependências fixadas em `analise/requirements.txt`. As fontes Latin Modern do TeX Live reproduzem a tipografia do artigo; sem elas, os gráficos utilizam uma fonte serifada alternativa.

Execute na raiz do repositório:

```bash
python3 -m venv .venv
.venv/bin/pip install -r analise/requirements.txt
.venv/bin/python analise/processar.py
```

| Arquivo | Responsabilidade |
| :-- | :-- |
| `analise/configuracao.json` | Identificadores, cores e parâmetros da campanha documentada. |
| `analise/comum.py` | Leitura do CSV, identificação das séries e estilo dos gráficos. |
| `analise/processar.py` | Verificação do hash e da janela, séries horárias, cobertura, auditoria e gráficos. |
| `analise/estatisticas.py` | Triagem restrita às tabelas descritivas e recálculo dos indicadores. |

As saídas são gravadas em `compilacao/analise/final/`, com subpastas `dados/`, `tabelas/` e `figuras/`. Compare as tabelas geradas com `dados/tabelas/`. A análise não sobrescreve o texto ou as figuras do relatório.

> ![Dica:](assets/avisos/dica.svg)
> A análise verifica condições específicas desta campanha, como a janela de 120 horas e os sete pares sinalizados. Revise essas condições, o manifesto e a configuração; alterar apenas as datas não basta.

## Compilar o relatório

Requisitos: GNU Make, pdfLaTeX, BibTeX e TeX Live com suporte a português, Latin Modern e os pacotes LaTeX recomendados, adicionais e gráficos. A compilação foi verificada com TeX Live 2025.

```bash
make pdf
```

O comando atualiza `infraestrutura-monitoramento-temperatura-umidade.pdf`. Os arquivos auxiliares e logs ficam em `compilacao/latex/`.

## Projeto Overleaf

Gere `distribuicao/artigo-overleaf.zip` com:

```bash
make pacote
```

O ZIP contém os fontes, recursos necessários e o PDF compilado, todos na raiz do projeto. O PDF também está disponível em `infraestrutura-monitoramento-temperatura-umidade.pdf` e no repositório. No Overleaf, selecione `Proposta.tex` como documento principal e `pdfLaTeX` como compilador.

“Your Project needs more compile time” indica que a compilação excedeu o limite da conta, não um erro no artigo. O limite não pode ser aumentado por configurações no ZIP. Para consultar o artigo sem recompilar, abra o PDF pronto; para compilar os fontes no Overleaf, será necessário mais tempo de compilação na conta.

## Autoria e atribuições

Os integrantes do projeto e o professor responsável estão identificados no relatório. O modelo LaTeX do professor e as marcas institucionais e dos produtos mantêm suas respectivas atribuições. O repositório não atribui uma nova licença a esses materiais.
