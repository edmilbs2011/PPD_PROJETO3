import socket
import threading
import json
import logging
from common.protocol import encode

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [BROKER] %(message)s",
    datefmt="%H:%M:%S",
)


class Broker:
    def __init__(self, host: str = "localhost", port: int = 5000):
        self.host = host
        self.port = port

        self._lock = threading.Lock()

        # topic → conjunto de sockets de clientes assinantes
        self.topics: dict[str, set] = {}

        # Conexões que enviaram list_topics ou subscribe (são clientes).
        # Apenas essas recebem broadcasts de topics_updated.
        self._client_conns: set[socket.socket] = set()

        # socket do sensor → conjunto de tópicos que ele registrou.
        # Usado para remover os tópicos quando o sensor desconecta.
        self._sensor_topics: dict[socket.socket, set[str]] = {}

        # Lock individual por socket para evitar escrita concorrente.
        # Sem esse lock, dois handler-threads enviando para o mesmo socket
        # ao mesmo tempo intercalam bytes e corrompem o JSON.
        self._conn_locks: dict[socket.socket, threading.Lock] = {}

    # ── Servidor ──────────────────────────────────────────────────────────────

    def start(self):
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind((self.host, self.port))
        server.listen(20)
        logging.info(f"Aguardando conexoes em {self.host}:{self.port}")
        while True:
            conn, addr = server.accept()
            with self._lock:
                self._conn_locks[conn] = threading.Lock()
            logging.info(f"Conectado: {addr}")
            threading.Thread(
                target=self._handle, args=(conn, addr), daemon=True
            ).start()

    # ── Handler de conexão ────────────────────────────────────────────────────

    def _handle(self, conn: socket.socket, addr):
        subscriptions: set[str] = set()
        buf = ""
        try:
            while True:
                chunk = conn.recv(4096).decode("utf-8")
                if not chunk:
                    break
                buf += chunk
                while "\n" in buf:
                    line, buf = buf.split("\n", 1)
                    line = line.strip()
                    if line:
                        try:
                            self._process(conn, json.loads(line), subscriptions)
                        except json.JSONDecodeError:
                            pass
        except OSError:
            pass
        finally:
            # Coleta assinantes afetados fora do lock para notificá-los depois
            affected: dict[socket.socket, list[str]] = {}

            with self._lock:
                self._client_conns.discard(conn)
                self._conn_locks.pop(conn, None)

                # Remove this connection from any client subscriptions
                for topic in subscriptions:
                    self.topics.get(topic, set()).discard(conn)

                # Remove os tópicos registrados por este sensor e coleta
                # quais clientes estavam assinando cada tópico removido
                registered = self._sensor_topics.pop(conn, set())
                for topic in registered:
                    for subscriber in self.topics.pop(topic, set()):
                        affected.setdefault(subscriber, []).append(topic)

            # Notifica cada cliente assinante sobre os tópicos removidos
            for sub_conn, removed_topics in affected.items():
                for topic in removed_topics:
                    self._send(sub_conn, {"type": "unsubscribed", "topic": topic})

            # Se algum tópico foi removido, atualiza a lista em todos os clientes
            if registered:
                self._broadcast_topics_updated()

            conn.close()
            logging.info(f"Desconectado: {addr}")

    # ── Processamento de mensagens ────────────────────────────────────────────

    def _process(self, conn: socket.socket, msg: dict, subscriptions: set):
        kind = msg.get("type")

        if kind == "register_topic":
            topic = msg["topic"]
            with self._lock:
                self.topics.setdefault(topic, set())
                # Associa o tópico à conexão do sensor para poder removê-lo
                # quando esse sensor desconectar
                self._sensor_topics.setdefault(conn, set()).add(topic)
            logging.info(f"Topico registrado: {topic}")
            self._broadcast_topics_updated()

        elif kind == "publish":
            topic = msg["topic"]
            with self._lock:
                subscribers = list(self.topics.setdefault(topic, set()))
            payload = encode({"type": "message", "topic": topic, "data": msg.get("data", {})})
            for sub in subscribers:
                self._send_raw(sub, payload)
            logging.info(f"Publicado em '{topic}': {msg.get('data', {})}")

        elif kind == "list_topics":
            with self._lock:
                # Marca esta conexão como cliente na primeira vez que pede tópicos
                self._client_conns.add(conn)
                topics = sorted(self.topics.keys())
            self._send(conn, {"type": "topics_list", "topics": topics})

        elif kind == "subscribe":
            topic = msg["topic"]
            with self._lock:
                self._client_conns.add(conn)
                self.topics.setdefault(topic, set()).add(conn)
            subscriptions.add(topic)
            self._send(conn, {"type": "subscribed", "topic": topic})
            logging.info(f"Assinatura em '{topic}'")

        elif kind == "unsubscribe":
            topic = msg["topic"]
            with self._lock:
                self.topics.get(topic, set()).discard(conn)
            subscriptions.discard(topic)
            self._send(conn, {"type": "unsubscribed", "topic": topic})

    # ── Envio ─────────────────────────────────────────────────────────────────

    def _send(self, conn: socket.socket, msg: dict) -> None:
        """Serializa msg e envia para conn com lock por socket."""
        self._send_raw(conn, encode(msg))

    def _send_raw(self, conn: socket.socket, payload: bytes) -> None:
        """Envia bytes pré-codificados para conn com lock por socket.

        O lock por socket garante que dois threads nunca escrevam no mesmo
        socket ao mesmo tempo, evitando intercalamento de bytes e corrupção
        do JSON recebido pelo cliente.
        """
        lock = self._conn_locks.get(conn)
        if lock is None:
            return
        with lock:
            try:
                conn.sendall(payload)
            except OSError:
                pass

    def _broadcast_topics_updated(self) -> None:
        """Notifica apenas conexões-cliente sobre mudanças na lista de tópicos.

        Conexões de sensores são excluídas: sensores nunca lêem sua socket,
        então enviar para elas encheria os buffers e bloquearia o loop de
        broadcast antes de alcançar os clientes.
        """
        with self._lock:
            topics = sorted(self.topics.keys())
            clients = list(self._client_conns)
        payload = encode({"type": "topics_updated", "topics": topics})
        for conn in clients:
            self._send_raw(conn, payload)
