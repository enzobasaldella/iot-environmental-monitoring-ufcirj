# IoT Environmental Monitoring

Distributed temperature and relative-humidity monitoring developed for the Embedded Systems course at UFCIRJ, Petrópolis. DHT11 sensors connected to ESP boards publish readings from different home networks to a public MQTT broker. A Raspberry Pi receives the messages, stores them on an external drive, and serves Grafana dashboards.

**[Read the report (Portuguese)](relatorio.pdf)** · **[LaTeX source](template/Proposta.tex)** · **[Reference firmware](template/codigos/firmware_esp8266.ino)**

## Overview

| Component | Responsibility |
| :-- | :-- |
| ESP + DHT11 | Read temperature and humidity; publish a JSON message every five seconds while connected. |
| HiveMQ | Route MQTT messages between independent networks. |
| Telegraf | Parse JSON and write the fields with `sensor_id` as a tag. |
| InfluxDB 2 | Persist time-series data on the Raspberry Pi's external drive. |
| Grafana | Query InfluxDB with Flux and display the measurements. |
| Tailscale | Provide authorized remote access to the Raspberry Pi and Grafana. |

```mermaid
flowchart LR
    ESP[ESP + DHT11] -->|Wi-Fi / MQTT| MQTT[HiveMQ]
    MQTT -->|subscription| T[Telegraf]
    subgraph PI[Raspberry Pi / Docker]
        T --> I[InfluxDB]
        I <--> G[Grafana]
    end
    I --> HD[External USB drive]
    U[Authorized users] <-->|Tailscale| G
```

Tailscale is used for access to the server. Sensor publishers only need Internet access and the MQTT settings below.

## Repository Structure

```text
.
├── README.md              # Setup, operation, analysis, and publication guide
├── Makefile               # Build the report and prepare the Overleaf archive
├── relatorio.pdf          # Compiled report
├── template/              # Self-contained professor's LaTeX structure
│   ├── Proposta.tex       # Main document; original section/appendix naming retained
│   ├── figuras/           # Only the figures used in the report
│   ├── tabelas/           # Tables included by the document
│   └── codigos/           # Firmware and sanitized service configurations
├── dados/                 # Compressed original CSV, query, manifest, reference tables
└── analise/               # Numerical analysis and the six report charts
```

`resultados/` and `entregas/` are generated locally and excluded from Git. Earlier drafts, unused images, old exports, and editing utilities are outside this repository.

## Publish Sensor Readings

### Hardware and Libraries

The supplied firmware targets **NodeMCU 1.0 / ESP8266**, with a **DHT11 on D4 (GPIO2)**. Install the ESP8266 board support package, PubSubClient, and the Adafruit DHT sensor library and its Adafruit Unified Sensor dependency in Arduino IDE.

Other boards, including ESP32, require matching board support, Wi-Fi headers, pin definitions, and chip-ID generation. The supplied sketch is the ESP8266 reference implementation, not a universal sketch.

1. Open `template/codigos/firmware_esp8266.ino`. If Arduino IDE asks to place it inside a same-named sketch folder, accept and edit that local copy.
2. Set `NOME_DO_SEU_WIFI`, `SENHA_DO_SEU_WIFI`, and the sensor pin/type for the actual wiring. Keep real credentials out of Git.
3. Select the board and serial port, upload, and open Serial Monitor at **115200 baud**.
4. Confirm the generated `sensor_id` and published messages. Each device must have a unique MQTT client ID.

### MQTT Contract

| Setting | Value |
| :-- | :-- |
| Broker | `broker.hivemq.com` |
| ESP TCP port | `1883` |
| Topic | `grupo_microcontroladores_2026.1/sensores` |
| Username/password | None for this public broker |
| Fields | `sensor_id` (string), `temperatura` and `umidade` (numbers) |

Example payload:

```json
{"sensor_id":"ESP8266-DHT11-350D9D","temperatura":25.4,"umidade":73.0}
```

The [HiveMQ WebSocket client](https://www.hivemq.com/demos/websocket-client/) can subscribe to the same topic using host `broker.hivemq.com`, port **8884**, and SSL enabled.

> [!NOTE]
> This experiment uses a public broker, unauthenticated publishing, and QoS 0. Topics and payloads are public; messages are not guaranteed to survive outages. Do not publish passwords or personal data. A private deployment should use an authenticated broker and TLS, with matching publisher and consumer settings.

## Resume the Existing Raspberry Pi

These steps apply to the existing installation described in the report. They do not require reinitializing the database or replacing its credentials.

1. Connect the external drive and power supply. Confirm the Raspberry Pi has a persistent Wi-Fi profile for the current network or a working Ethernet connection. Login at the local console is not required for background services.
2. Access the Pi through SSH using its current LAN or Tailscale address. Tailscale membership and access are managed by the professor.
3. **Verify the external drive before starting database writes**:

```bash
lsblk -f
findmnt /mnt/hd-externo-500GB
df -hT /mnt/hd-externo-500GB
```

The mount must correspond to the external drive, not the SD card's root filesystem. Appendix C records the original UUID and mount options. A replacement drive has its own UUID and must be configured accordingly.

4. Inspect and resume the existing services:

```bash
sudo systemctl start docker
docker compose -f /home/iot/compose.yaml ps
# Also starts containers explicitly stopped at the end of the experiment:
docker compose -f /home/iot/compose.yaml up -d
docker logs --tail 50 telegraf-mqtt
curl -fsS http://127.0.0.1:8086/health
curl -fsS http://127.0.0.1:3000/api/health
```

5. Power one sensor and verify that its recent temperature and humidity points arrive in InfluxDB. Then connect the remaining publishers. The `last()` Flux query in Appendix C checks recent values by sensor and field.
6. On an authorized device connected to Tailscale, open `http://<RASPBERRY_TAILSCALE_IP>:3000` and log into the existing Grafana installation. Use its current Tailscale IP; this repository does not assign it.

The Docker services use `restart: unless-stopped`. An explicitly stopped container must be started again. Automatic restarts do not repair a disconnected USB drive, invalid Wi-Fi credentials, or a missing mount. The setup has no durable sensor-side queue to recover readings lost while the server is unavailable.

### New Installation or New Collection

The Compose and Telegraf files in `template/codigos/` are sanitized configuration references. Fill their credential placeholders **in local copies**, ensure the drive is mounted, and match the InfluxDB organization, bucket, and write token. The original layout uses `/home/iot/compose.yaml` and `/home/iot/etc/telegraf.conf`.

The reported service versions were InfluxDB 2.7.12, Telegraf 1.31.3, and Grafana 13.0.2. The archived Compose example uses broader image tags; select and test explicit versions when rebuilding. Initial database environment variables do not reset an already initialized database.

Grafana dashboards remain in the existing Grafana volume; their JSON exports are not included here. On a fresh installation, configure an InfluxDB Flux data source for the same organization and bucket, and create panels for measurement `leituras`, fields `temperatura` and `umidade`, grouped by `sensor_id`.

For a new collection, define a new time window and preserve the previous dataset. Use `dados/consulta.flux` as the export-query reference, adjusting the start and stop timestamps. Retain the sensor IDs, document any new hardware or placement, and verify reception before leaving the installation unattended.

## Dataset and Analysis

The recorded window is **26 November 2026, 17:00, through 1 December 2026, 17:00 (UTC−3)**: **120 hours / five complete days**, with an exclusive upper bound.

- Four associated sensor IDs: `12CFA4`, `350D9D`, `DD4CD5`, and `4854A7`.
- 621,129 numeric field records in the original export.
- 310,304 complete temperature/humidity pairs; 520 incomplete instants and one unassociated field record are audited separately.
- Coverage is the fraction of minutes with at least one complete pair. It is not electrical uptime or MQTT delivery rate.
- Seven pairs with humidity zero and `0 <= temperature < 1 °C` are excluded only from the descriptive tables. All indicators and N are recalculated. Raw records, hourly curves, and coverage retain these pairs; their cause was not established.

`dados/leituras.csv.gz` is a lossless gzip copy of the original annotated InfluxDB CSV. Its decompressed SHA-256 is recorded in `dados/manifesto.json`. No missing values are interpolated or replaced with zero.

### Reproduce the Numerical Results

Use Python 3.12 or newer. Latin Modern fonts from TeX Live reproduce the report's typography; otherwise the plotting code falls back to an available serif font.

```bash
python3 -m venv .venv
.venv/bin/pip install -r analise/requirements.txt
.venv/bin/python analise/processar.py
```

The script validates the source hash and time window, then produces normalized readings, hourly series, audit tables, and the six report charts under `resultados/final/`. Compare the resulting tables with `dados/tabelas/`. It does not overwrite the article's prose or figures. Review numerical or visual changes before copying regenerated publication assets into `template/`.

This analysis is specific to the supplied five-day experiment, including assertions for its window and seven flagged pairs. Reusing it for a new experiment requires reviewing those checks and `analise/configuracao.json`.

## Build the Report and Use Overleaf

The article retains the professor's main file `Proposta.tex`, section files, appendices, bibliography, and bibliography style. Its content is in Portuguese.

Local requirements: GNU Make, pdfLaTeX, BibTeX, and a TeX Live installation with Portuguese language support, Latin Modern, recommended/extra LaTeX packages, and graphics packages. The document uses `listings`; Python, `minted`, and shell escape are not required for compilation.

```bash
make pdf
make overleaf
```

`make pdf` updates `relatorio.pdf`. `make overleaf` creates `entregas/relatorio_3_overleaf.zip` containing only the self-contained LaTeX project and its required images, tables, and appendix code files.

In Overleaf, upload that ZIP as a project, set **Proposta.tex** as the main document and **pdfLaTeX** as the compiler. When updating the professor's existing project, preserve the same folder structure and replace the corresponding files. The source was validated locally with TeX Live 2025; the Overleaf server build must still be checked after upload.

## Attribution

The report identifies the project participants and course supervisor. The professor's LaTeX template and institutional/product logos retain their respective attribution. This repository does not assign a new license to those materials.
