import tkinter as tk
from tkinter import ttk, messagebox
from sensor.sensor import Sensor
from sensor.sensor_panel import SensorControlPanel
from sensor import SENSOR_CLASSES


class SensorApp:
    """
    Janela standalone para um único sensor.

    sensor_class=None      → usuário escolhe o tipo no combobox.
    sensor_class=<Classe>  → tipo fixo, combobox desabilitado.

    O campo ID é pré-preenchido com o próximo ID sequencial sugerido
    (ex.: T1, U2, V3) e pode ser editado antes da conexão.
    """

    def __init__(self, sensor_class: type[Sensor] | None = None):
        self.root = tk.Tk()
        self.root.title("Sensor IoT — MOM")
        self.root.resizable(False, False)

        self._forced_class = sensor_class
        self._sensor: Sensor | None = None

        self._build_ui()
        self._refresh_id_suggestion()

    # ── UI ────────────────────────────────────────────────────────────────────

    def _build_ui(self):
        pad = {"padx": 10, "pady": 6}

        # ── Configuração ────────────────────────────────────────────────────
        cfg = ttk.LabelFrame(self.root, text="Configuração do Sensor", padding=10)
        cfg.grid(row=0, column=0, **pad, sticky="ew")

        ttk.Label(cfg, text="Tipo:").grid(row=0, column=0, sticky="w")
        initial_type = (
            self._forced_class.sensor_type if self._forced_class else list(SENSOR_CLASSES)[0]
        )
        self.type_var = tk.StringVar(value=initial_type)
        self.type_cb = ttk.Combobox(
            cfg,
            textvariable=self.type_var,
            values=list(SENSOR_CLASSES),
            state="disabled" if self._forced_class else "readonly",
            width=14,
        )
        self.type_cb.grid(row=0, column=1, padx=4)
        self.type_cb.bind("<<ComboboxSelected>>", lambda _: self._refresh_id_suggestion())

        ttk.Label(cfg, text="ID:").grid(row=0, column=2, sticky="w", padx=(12, 0))
        self.id_var = tk.StringVar()
        ttk.Entry(cfg, textvariable=self.id_var, width=8).grid(row=0, column=3, padx=4)

        ttk.Label(cfg, text="Host:").grid(row=1, column=0, sticky="w", pady=(4, 0))
        self.host_var = tk.StringVar(value="localhost")
        ttk.Entry(cfg, textvariable=self.host_var, width=14).grid(
            row=1, column=1, padx=4, pady=(4, 0)
        )

        ttk.Label(cfg, text="Porta:").grid(
            row=1, column=2, sticky="w", padx=(12, 0), pady=(4, 0)
        )
        self.port_var = tk.StringVar(value="5000")
        ttk.Entry(cfg, textvariable=self.port_var, width=8).grid(
            row=1, column=3, padx=4, pady=(4, 0)
        )

        self.btn_connect = ttk.Button(
            cfg, text="Conectar ao Broker", command=self._connect
        )
        self.btn_connect.grid(row=2, column=0, columnspan=4, pady=(10, 0))

        # ── Status ──────────────────────────────────────────────────────────
        self.status_var = tk.StringVar(value="Desconectado")
        self.status_lbl = ttk.Label(
            self.root,
            textvariable=self.status_var,
            foreground="red",
            font=("Helvetica", 9, "italic"),
        )
        self.status_lbl.grid(row=1, column=0, pady=2)

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _current_class(self) -> type[Sensor]:
        return self._forced_class or SENSOR_CLASSES[self.type_var.get()]

    def _refresh_id_suggestion(self):
        self.id_var.set(self._current_class().peek_next_id())

    # ── Ações ────────────────────────────────────────────────────────────────

    def _connect(self):
        try:
            host = self.host_var.get().strip()
            port = int(self.port_var.get().strip())
            cls = self._current_class()
            raw_id = self.id_var.get().strip() or None
            self._sensor = cls(sensor_id=raw_id, broker_host=host, broker_port=port)
        except Exception as exc:
            messagebox.showerror("Erro de Conexão", str(exc))
            return

        self.root.title(f"Sensor [{self._sensor.topic}]")
        self.status_var.set(
            f"Conectado  |  ID: {self._sensor.sensor_id}  |  Tópico: {self._sensor.topic}"
        )
        self.status_lbl.configure(foreground="green")
        self.btn_connect.configure(state="disabled")
        self.type_cb.configure(state="disabled")

        # Painel de controle criado após a conexão com o sensor já disponível
        panel = SensorControlPanel(self.root, self._sensor)
        panel.grid(row=2, column=0, padx=10, pady=6, sticky="nsew")
        self.root.rowconfigure(2, weight=1)

    def run(self):
        self.root.mainloop()
        if self._sensor:
            self._sensor.close()
