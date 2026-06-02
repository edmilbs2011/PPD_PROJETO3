import socket
from common.protocol import encode

# Contadores de sequência por prefixo de ID (T, U, V).
# Compartilhados entre todas as subclasses do mesmo prefixo.
_counters: dict[str, int] = {}


class Sensor:
    """
    Sensor genérico — base para todos os tipos concretos.

    Subclasses devem definir:
        sensor_type : str   — nome do parâmetro monitorado
        unit        : str   — unidade de medida
        default_min : float — limite mínimo padrão
        default_max : float — limite máximo padrão
        id_prefix   : str   — letra que inicia os IDs (T, U ou V)
    """

    sensor_type: str = ""
    unit: str = ""
    default_min: float = 0.0
    default_max: float = 100.0
    id_prefix: str = ""

    # ── Geração de ID ─────────────────────────────────────────────────────────

    @classmethod
    def next_id(cls) -> str:
        """Incrementa o contador e retorna o próximo ID (ex.: T1, U2, V3)."""
        _counters[cls.id_prefix] = _counters.get(cls.id_prefix, 0) + 1
        return f"{cls.id_prefix}{_counters[cls.id_prefix]}"

    @classmethod
    def peek_next_id(cls) -> str:
        """Retorna qual seria o próximo ID sem alterar o contador."""
        return f"{cls.id_prefix}{_counters.get(cls.id_prefix, 0) + 1}"

    # ── Ciclo de vida ─────────────────────────────────────────────────────────

    def __init__(
        self,
        sensor_id: str | None = None,
        broker_host: str = "localhost",
        broker_port: int = 5000,
    ):
        """
        sensor_id=None  → ID gerado automaticamente via next_id().
        sensor_id="T3"  → ID explícito; contador é avançado se necessário
                          para evitar colisões futuras.
        """
        if sensor_id:
            self.sensor_id = sensor_id
            # Avança o contador se o ID manual estiver à frente dele
            prefix = self.__class__.id_prefix
            tail = sensor_id[len(prefix):]
            if sensor_id.startswith(prefix) and tail.isdigit():
                num = int(tail)
                if num > _counters.get(prefix, 0):
                    _counters[prefix] = num
        else:
            self.sensor_id = self.__class__.next_id()

        self.topic = f"{self.sensor_type}/{self.sensor_id}"
        self.current_value: float = 0.0
        self.min_limit: float | None = self.default_min
        self.max_limit: float | None = self.default_max

        self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._sock.connect((broker_host, broker_port))
        self._send({"type": "register_topic", "topic": self.topic})

    # ── API pública ───────────────────────────────────────────────────────────

    def set_value(self, value: float) -> str | None:
        """Atualiza leitura e publica alerta no broker se limite for violado."""
        self.current_value = value
        alert = self._check_limits(value)
        if alert:
            self._publish(alert)
        return alert

    def set_limits(self, min_limit: float | None, max_limit: float | None) -> None:
        self.min_limit = min_limit
        self.max_limit = max_limit

    def close(self) -> None:
        self._sock.close()

    # ── Lógica interna ────────────────────────────────────────────────────────

    def _check_limits(self, value: float) -> str | None:
        if self.max_limit is not None and value > self.max_limit:
            return (
                f"Valor {value:.2f}{self.unit} excedeu o MAXIMO "
                f"({self.max_limit:.2f}{self.unit})"
            )
        if self.min_limit is not None and value < self.min_limit:
            return (
                f"Valor {value:.2f}{self.unit} esta abaixo do MINIMO "
                f"({self.min_limit:.2f}{self.unit})"
            )
        return None

    def _publish(self, alert_msg: str) -> None:
        self._send({
            "type": "publish",
            "topic": self.topic,
            "data": {
                "sensor_id": self.sensor_id,
                "type": self.sensor_type,
                "value": self.current_value,
                "unit": self.unit,
                "alert": alert_msg,
            },
        })

    def _send(self, msg: dict) -> None:
        try:
            self._sock.sendall(encode(msg))
        except OSError:
            pass
