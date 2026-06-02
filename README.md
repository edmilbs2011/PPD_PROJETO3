# Projeto MOM — Middleware Orientado a Mensagens

Simulação de uma rede IoT com sensores publicando leituras em um broker
centralizado e clientes assinando tópicos de interesse.

---

## Visão geral da arquitetura

```
┌──────────────┐   publish / register_topic   ┌─────────────────┐
│   Sensores   │ ───────────────────────────► │                 │
│  (T, U, V)   │                              │     Broker      │
└──────────────┘                              │  (pub/sub TCP)  │
                                              │                 │
┌──────────────┐   subscribe / message        │                 │
│   Clientes   │ ◄─────────────────────────── │                 │
└──────────────┘                              └─────────────────┘
```

A comunicação usa **TCP sockets** com mensagens **JSON delimitadas por `\n`**.

---

## Estrutura do projeto

```
PPD_Projeto3/
├── broker/
│   └── broker.py            # Servidor pub/sub multithreaded
├── client/
│   └── client_app.py        # Interface gráfica do Cliente (tkinter)
├── common/
│   └── protocol.py          # encode() / decode() JSON sobre TCP
├── sensor/
│   ├── sensor.py            # Classe base genérica Sensor
│   ├── temperatura.py       # TemperaturaSensor  (prefixo T, °C)
│   ├── umidade.py           # UmidadeSensor      (prefixo U, %)
│   ├── velocidade.py        # VelocidadeSensor   (prefixo V, km/h)
│   ├── sensor_panel.py      # SensorControlPanel — widget reutilizável
│   ├── sensor_app.py        # SensorApp — janela standalone (sensor único)
│   └── sensor_manager.py    # SensorManager — gerenciador multi-sensor (abas)
├── run_broker.py            # Inicializa o Broker
├── run_sensor.py            # Abre o gerenciador (tipo livre)
├── run_sensor_temperatura.py# Abre o gerenciador fixado em Temperatura
├── run_sensor_umidade.py    # Abre o gerenciador fixado em Umidade
├── run_sensor_velocidade.py # Abre o gerenciador fixado em Velocidade
└── run_client.py            # Abre o Cliente
```

---

## Dependências

O projeto usa **apenas a biblioteca padrão do Python**. Nenhuma instalação
adicional é necessária.

| Módulo         | Uso                                    |
|----------------|----------------------------------------|
| `socket`       | Comunicação TCP entre broker e nós     |
| `threading`    | Múltiplas conexões simultâneas         |
| `tkinter`      | Interface gráfica (sensores e clientes)|
| `json`         | Serialização das mensagens do protocolo|
| `logging`      | Log do broker no terminal              |

**Versão mínima do Python: 3.10** (usa `X | Y` para type hints).

---

## Como executar

> Abra **três terminais** separados, todos no diretório `PPD_Projeto3/`.
> O broker deve ser iniciado primeiro.

### 1 — Broker

```bash
python3 run_broker.py
```

Aguarda conexões em `localhost:5000`. Mantém o terminal aberto durante toda a sessão.

### 2 — Sensores

Escolha uma das opções abaixo (pode abrir quantas janelas quiser):

```bash
# Gerenciador genérico — escolha o tipo na interface
python3 run_sensor.py

# Gerenciador fixado em um tipo específico
python3 run_sensor_temperatura.py
python3 run_sensor_umidade.py
python3 run_sensor_velocidade.py
```

Cada janela é um **Gerenciador de Sensores** com abas. Use o botão
**＋ Adicionar Sensor** para criar quantos sensores quiser.

### 3 — Clientes

```bash
python3 run_client.py
```

Pode ser aberto em múltiplas instâncias simultaneamente.

---

## Sensores — IDs e tipos

Os IDs são gerados **automaticamente** de forma sequencial com prefixo por tipo:

| Tipo        | Prefixo | Exemplos de ID | Unidade | Faixa padrão     |
|-------------|---------|----------------|---------|------------------|
| Temperatura | `T`     | T1, T2, T3 … | °C      | −20 °C a 60 °C   |
| Umidade     | `U`     | U1, U2, U3 … | %       | 0 % a 100 %      |
| Velocidade  | `V`     | V1, V2, V3 … | km/h    | 0 km/h a 300 km/h|

O campo **Próximo ID** na interface mostra o ID que será atribuído ao próximo
sensor criado. Múltiplos sensores do mesmo tipo podem coexistir com IDs distintos.

---

## Funcionamento

### Sensor

1. Selecione o tipo e confirme o Host/Porta do broker.
2. Clique em **＋ Adicionar Sensor** — uma nova aba é criada.
3. Na aba do sensor:
   - **Definir Valor** → atualiza a leitura atual.
   - **Aplicar Limites** → configura mínimo e máximo.
   - Ao ultrapassar um limite, o sensor **publica automaticamente** um alerta
     no broker e registra a ocorrência no log.

### Cliente

1. Conecte ao broker (Host/Porta).
2. A lista **Tópicos Disponíveis** é preenchida automaticamente.
3. Selecione um ou mais tópicos e clique em **+ Assinar**.
4. As mensagens recebidas (com Sensor ID, valor e alerta) aparecem no painel
   direito em tempo real.
5. Para cancelar uma assinatura, selecione-a em **Assinaturas Ativas** e clique
   em **− Cancelar Assinatura**.

---

## Protocolo de mensagens

Todas as mensagens são objetos JSON terminados em `\n`, enviados via TCP.

| Direção           | `type`            | Campos relevantes                        |
|-------------------|-------------------|------------------------------------------|
| Sensor → Broker   | `register_topic`  | `topic`                                  |
| Sensor → Broker   | `publish`         | `topic`, `data` {sensor_id, type, value, unit, alert} |
| Cliente → Broker  | `list_topics`     | —                                        |
| Cliente → Broker  | `subscribe`       | `topic`                                  |
| Cliente → Broker  | `unsubscribe`     | `topic`                                  |
| Broker → Cliente  | `topics_list`     | `topics[]`                               |
| Broker → Cliente  | `topics_updated`  | `topics[]`  (broadcast automático)       |
| Broker → Cliente  | `message`         | `topic`, `data`                          |
| Broker → Cliente  | `subscribed`      | `topic`                                  |
| Broker → Cliente  | `unsubscribed`    | `topic`                                  |

---

## Exemplo de sessão

```
Terminal 1            Terminal 2                  Terminal 3
─────────────         ─────────────────────────   ──────────────────────
python3               python3                     python3
run_broker.py         run_sensor_temperatura.py   run_client.py
                      → Adiciona T1 (−20/60 °C)  → Conecta ao broker
                      → Define valor: 65 °C       → Assina temperatura/T1
                      → ALERTA publicado ──────────────────────────────►
                                                  Mensagem exibida:
                                                  Sensor ID: T1
                                                  Leitura: 65.00 °C
                                                  ⚠ ALERTA: ...
```

---

## Autores

Projeto desenvolvido para a disciplina de **Programação Paralela e Distribuída**.
