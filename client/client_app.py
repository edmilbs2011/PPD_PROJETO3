import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import socket
import threading
import json
from datetime import datetime
from common.protocol import encode

TYPE_CONFIG: dict[str, dict] = {
    "temperatura": {"label": "Temperatura", "color": "#c0392b", "icon": "🌡"},
    "umidade":     {"label": "Umidade",     "color": "#2471a3", "icon": "💧"},
    "velocidade":  {"label": "Velocidade",  "color": "#1e8449", "icon": "💨"},
}


# ── Painel de mensagens por tipo ──────────────────────────────────────────────

class MessagePanel(ttk.Frame):
    """
    Painel integrado à janela principal para exibir mensagens de um tipo de sensor.
    Possui cabeçalho colorido, área de texto rolável, contador e botão Limpar.
    """

    def __init__(self, parent, sensor_type: str):
        super().__init__(parent)
        cfg = TYPE_CONFIG[sensor_type]
        self.sensor_type = sensor_type
        self._count = 0
        self._build(cfg)

    def _build(self, cfg: dict):
        # ── Cabeçalho colorido ───────────────────────────────────────────────
        hdr = tk.Frame(self, bg=cfg["color"], pady=4)
        hdr.pack(fill="x")
        tk.Label(
            hdr,
            text=f"{cfg['icon']}  {cfg['label']}",
            bg=cfg["color"],
            fg="white",
            font=("Helvetica", 10, "bold"),
        ).pack(side="left", padx=8)

        # ── Área de mensagens ────────────────────────────────────────────────
        self.messages = scrolledtext.ScrolledText(
            self, state="disabled", wrap="word", font=("Helvetica", 9)
        )
        self.messages.pack(fill="both", expand=True)

        # Tags configuradas uma única vez
        self.messages.tag_config(
            "header", foreground=cfg["color"], font=("Helvetica", 9, "bold")
        )
        self.messages.tag_config(
            "alert", foreground="#c0392b", font=("Helvetica", 9, "bold")
        )
        self.messages.tag_config("value", foreground="#1a6e1a", font=("Helvetica", 9))
        self.messages.tag_config("meta",  foreground="#555",    font=("Helvetica", 9))

        # ── Rodapé ───────────────────────────────────────────────────────────
        footer = ttk.Frame(self)
        footer.pack(fill="x", padx=4, pady=2)
        self.count_var = tk.StringVar(value="nenhuma mensagem")
        ttk.Label(
            footer, textvariable=self.count_var,
            foreground="gray", font=("Helvetica", 8)
        ).pack(side="left")
        ttk.Button(footer, text="Limpar", command=self._clear).pack(side="right")

    # ── API ──────────────────────────────────────────────────────────────────

    def append(self, msg: dict) -> None:
        topic     = msg.get("topic", "?")
        data      = msg.get("data", {})
        ts        = datetime.now().strftime("%H:%M:%S")
        sensor_id = data.get("sensor_id", "?")
        value     = data.get("value", "?")
        unit      = data.get("unit", "")
        alert     = data.get("alert", "")

        self.messages.configure(state="normal")
        self.messages.insert("end", f"\n▶ [{ts}]  Tópico: {topic}\n", "header")
        self.messages.insert("end", f"   Sensor ID : {sensor_id}\n",       "meta")
        self.messages.insert("end", f"   Leitura   : {value} {unit}\n",    "value")
        if alert:
            self.messages.insert("end", f"   ⚠ ALERTA : {alert}\n", "alert")
        self.messages.see("end")
        self.messages.configure(state="disabled")

        self._count += 1
        plural = "s" if self._count != 1 else ""
        self.count_var.set(f"{self._count} mensagem{plural}")

    def _clear(self) -> None:
        self.messages.configure(state="normal")
        self.messages.delete("1.0", "end")
        self.messages.configure(state="disabled")
        self._count = 0
        self.count_var.set("nenhuma mensagem")


# ── Janela principal ──────────────────────────────────────────────────────────

class ClientApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Cliente IoT — MOM")
        self.root.geometry("1000x660")
        self.root.minsize(820, 500)

        self.sock: socket.socket | None = None
        self.subscriptions: set[str] = set()
        self.msg_panels: dict[str, MessagePanel] = {}

        self._build_ui()

    # ── UI ────────────────────────────────────────────────────────────────────

    def _build_ui(self):
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(1, weight=1)

        # ── Barra de conexão (faixa superior) ───────────────────────────────
        conn = ttk.LabelFrame(self.root, text="Conexão ao Broker", padding=8)
        conn.grid(row=0, column=0, padx=10, pady=8, sticky="ew")

        ttk.Label(conn, text="Host:").grid(row=0, column=0, sticky="w")
        self.host_var = tk.StringVar(value="localhost")
        ttk.Entry(conn, textvariable=self.host_var, width=14).grid(
            row=0, column=1, padx=4
        )

        ttk.Label(conn, text="Porta:").grid(row=0, column=2, sticky="w", padx=(10, 0))
        self.port_var = tk.StringVar(value="5000")
        ttk.Entry(conn, textvariable=self.port_var, width=8).grid(
            row=0, column=3, padx=4
        )

        self.btn_connect = ttk.Button(conn, text="Conectar", command=self._connect)
        self.btn_connect.grid(row=0, column=4, padx=10)

        self.status_var = tk.StringVar(value="Desconectado")
        self.status_lbl = ttk.Label(
            conn, textvariable=self.status_var,
            foreground="red", font=("Helvetica", 9, "italic")
        )
        self.status_lbl.grid(row=0, column=5, padx=4)

        # ── Área principal: divisão horizontal ──────────────────────────────
        h_pane = ttk.PanedWindow(self.root, orient="horizontal")
        h_pane.grid(row=1, column=0, padx=8, pady=(0, 8), sticky="nsew")

        # ── Painel esquerdo: tópicos e assinaturas ───────────────────────────
        left = ttk.Frame(h_pane, padding=4)
        h_pane.add(left, weight=0)
        left.columnconfigure(0, weight=1)
        left.rowconfigure(1, weight=2)
        left.rowconfigure(4, weight=1)

        ttk.Label(
            left, text="Tópicos Disponíveis", font=("Helvetica", 10, "bold")
        ).grid(row=0, column=0, columnspan=2, sticky="w")

        self.topic_lb = tk.Listbox(left, selectmode="extended", width=26)
        self.topic_lb.grid(row=1, column=0, sticky="nsew")
        sb1 = ttk.Scrollbar(left, orient="vertical", command=self.topic_lb.yview)
        sb1.grid(row=1, column=1, sticky="ns")
        self.topic_lb.configure(yscrollcommand=sb1.set)

        btn_row = ttk.Frame(left)
        btn_row.grid(row=2, column=0, columnspan=2, pady=4, sticky="ew")
        self.btn_refresh = ttk.Button(
            btn_row, text="⟳ Atualizar",
            command=self._list_topics, state="disabled"
        )
        self.btn_refresh.pack(side="left", padx=2)
        self.btn_sub = ttk.Button(
            btn_row, text="+ Assinar",
            command=self._subscribe, state="disabled"
        )
        self.btn_sub.pack(side="left", padx=2)

        ttk.Label(
            left, text="Assinaturas Ativas", font=("Helvetica", 10, "bold")
        ).grid(row=3, column=0, columnspan=2, sticky="w", pady=(8, 0))

        self.sub_lb = tk.Listbox(left, selectmode="extended", width=26)
        self.sub_lb.grid(row=4, column=0, sticky="nsew")
        sb2 = ttk.Scrollbar(left, orient="vertical", command=self.sub_lb.yview)
        sb2.grid(row=4, column=1, sticky="ns")
        self.sub_lb.configure(yscrollcommand=sb2.set)

        self.btn_unsub = ttk.Button(
            left, text="− Cancelar Assinatura",
            command=self._unsubscribe, state="disabled"
        )
        self.btn_unsub.grid(row=5, column=0, columnspan=2, pady=4, sticky="ew")

        # ── Painel direito: três painéis de mensagens (divisão vertical) ────
        v_pane = ttk.PanedWindow(h_pane, orient="vertical")
        h_pane.add(v_pane, weight=1)

        for sensor_type in TYPE_CONFIG:
            panel = MessagePanel(v_pane, sensor_type)
            v_pane.add(panel, weight=1)
            self.msg_panels[sensor_type] = panel

    # ── Rede ─────────────────────────────────────────────────────────────────

    def _connect(self):
        try:
            host = self.host_var.get().strip()
            port = int(self.port_var.get().strip())
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.connect((host, port))

            self.status_var.set(f"Conectado a {host}:{port}")
            self.status_lbl.configure(foreground="green")
            self.btn_connect.configure(state="disabled")
            for btn in (self.btn_refresh, self.btn_sub, self.btn_unsub):
                btn.configure(state="normal")

            threading.Thread(target=self._receive_loop, daemon=True).start()
            self._list_topics()
        except Exception as exc:
            messagebox.showerror("Erro de Conexão", str(exc))

    def _receive_loop(self):
        buf = ""
        try:
            while True:
                chunk = self.sock.recv(4096).decode("utf-8")
                if not chunk:
                    break
                buf += chunk
                while "\n" in buf:
                    line, buf = buf.split("\n", 1)
                    line = line.strip()
                    if line:
                        try:
                            self.root.after(0, self._handle, json.loads(line))
                        except json.JSONDecodeError:
                            pass
        except OSError:
            pass

    def _send(self, msg: dict) -> None:
        if self.sock:
            try:
                self.sock.sendall(encode(msg))
            except OSError:
                pass

    # ── Tratamento de mensagens ───────────────────────────────────────────────

    def _handle(self, msg: dict) -> None:
        kind = msg.get("type")

        if kind in ("topics_list", "topics_updated"):
            self._update_topics(msg.get("topics", []))
        elif kind == "message":
            self._route_message(msg)
        elif kind == "subscribed":
            self.subscriptions.add(msg.get("topic", ""))
            self._refresh_sub_list()
        elif kind == "unsubscribed":
            self.subscriptions.discard(msg.get("topic", ""))
            self._refresh_sub_list()

    def _route_message(self, msg: dict) -> None:
        """Encaminha a mensagem ao painel correto pelo prefixo do tópico."""
        topic = msg.get("topic", "")
        sensor_type = topic.split("/")[0] if "/" in topic else ""
        if sensor_type in self.msg_panels:
            self.msg_panels[sensor_type].append(msg)

    # ── Ações ─────────────────────────────────────────────────────────────────

    def _update_topics(self, topics: list[str]) -> None:
        self.topic_lb.delete(0, "end")
        for t in sorted(topics):
            self.topic_lb.insert("end", t)

        # Remove do estado interno as assinaturas cujos tópicos
        # deixaram de existir (sensor removido do broker)
        stale = self.subscriptions - set(topics)
        if stale:
            self.subscriptions -= stale
            self._refresh_sub_list()

    def _list_topics(self) -> None:
        self._send({"type": "list_topics"})

    def _subscribe(self) -> None:
        for idx in self.topic_lb.curselection():
            topic = self.topic_lb.get(idx)
            if topic not in self.subscriptions:
                self._send({"type": "subscribe", "topic": topic})

    def _unsubscribe(self) -> None:
        for idx in self.sub_lb.curselection():
            self._send({"type": "unsubscribe", "topic": self.sub_lb.get(idx)})

    def _refresh_sub_list(self) -> None:
        self.sub_lb.delete(0, "end")
        for t in sorted(self.subscriptions):
            self.sub_lb.insert("end", t)

    def run(self):
        self.root.mainloop()
        if self.sock:
            self.sock.close()
