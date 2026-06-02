import tkinter as tk
from tkinter import ttk, messagebox
from sensor.sensor import Sensor
from sensor.sensor_panel import SensorControlPanel
from sensor import SENSOR_CLASSES


class SensorFrame(ttk.Frame):
    """
    Aba do Notebook para um único sensor.
    Composta por um cabeçalho informativo e um SensorControlPanel.
    """

    def __init__(self, parent: ttk.Notebook, sensor: Sensor, on_remove=None):
        super().__init__(parent, padding=10)
        self.sensor = sensor
        self._on_remove = on_remove
        self._build()

    def _build(self):
        # ── Cabeçalho ───────────────────────────────────────────────────────
        header = ttk.Frame(self)
        header.pack(fill="x", pady=(0, 6))
        ttk.Label(
            header,
            text=(
                f"{self.sensor.sensor_type.capitalize()}"
                f"  —  ID: {self.sensor.sensor_id}"
                f"  —  Tópico: {self.sensor.topic}"
            ),
            font=("Helvetica", 10, "bold"),
        ).pack(side="left")
        ttk.Button(header, text="✕ Remover", command=self._remove).pack(side="right")

        # ── Painel de controle compartilhado ─────────────────────────────────
        SensorControlPanel(self, self.sensor).pack(fill="both", expand=True)

    def _remove(self):
        if messagebox.askyesno(
            "Remover Sensor",
            f"Remover sensor '{self.sensor.topic}'?",
            parent=self,
        ):
            if self._on_remove:
                self._on_remove(self)


class SensorManager:
    """
    Gerenciador de sensores com interface em abas (Notebook).

    IDs gerados automaticamente:
        Temperatura → T1, T2, T3, …
        Umidade     → U1, U2, U3, …
        Velocidade  → V1, V2, V3, …

    Múltiplos sensores do mesmo tipo coexistem com IDs distintos.
    O tipo pode ser pré-fixado via `default_type` (ex.: "umidade").
    """

    def __init__(self, default_type: str | None = None):
        self.root = tk.Tk()
        self.root.title("Gerenciador de Sensores IoT — MOM")
        self.root.minsize(540, 540)

        self._default_type = default_type
        self._frames: dict[str, SensorFrame] = {}
        self._placeholder: ttk.Frame | None = None

        self._build_ui()

    # ── UI ────────────────────────────────────────────────────────────────────

    def _build_ui(self):
        bar = ttk.LabelFrame(self.root, text="Adicionar Novo Sensor", padding=8)
        bar.pack(fill="x", padx=10, pady=8)

        ttk.Label(bar, text="Host:").grid(row=0, column=0, sticky="w")
        self.host_var = tk.StringVar(value="localhost")
        ttk.Entry(bar, textvariable=self.host_var, width=14).grid(row=0, column=1, padx=4)

        ttk.Label(bar, text="Porta:").grid(row=0, column=2, sticky="w", padx=(8, 0))
        self.port_var = tk.StringVar(value="5000")
        ttk.Entry(bar, textvariable=self.port_var, width=7).grid(row=0, column=3, padx=4)

        ttk.Label(bar, text="Tipo:").grid(row=1, column=0, sticky="w", pady=(6, 0))
        initial = self._default_type or list(SENSOR_CLASSES)[0]
        self.type_var = tk.StringVar(value=initial)
        cb = ttk.Combobox(
            bar,
            textvariable=self.type_var,
            values=list(SENSOR_CLASSES),
            state="disabled" if self._default_type else "readonly",
            width=14,
        )
        cb.grid(row=1, column=1, padx=4, pady=(6, 0))
        cb.bind("<<ComboboxSelected>>", lambda _: self._update_preview())

        ttk.Label(bar, text="Próximo ID:").grid(
            row=1, column=2, sticky="w", padx=(8, 0), pady=(6, 0)
        )
        self.id_preview_var = tk.StringVar()
        ttk.Label(
            bar,
            textvariable=self.id_preview_var,
            font=("Helvetica", 11, "bold"),
            foreground="#1a4fa0",
            width=6,
        ).grid(row=1, column=3, padx=4, pady=(6, 0), sticky="w")

        ttk.Button(
            bar, text="＋  Adicionar Sensor", command=self._add_sensor
        ).grid(row=2, column=0, columnspan=4, pady=(10, 2))

        self._update_preview()

        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self._show_placeholder()

    def _show_placeholder(self):
        self._placeholder = ttk.Frame(self.notebook)
        ttk.Label(
            self._placeholder,
            text="Nenhum sensor ativo.\nUse o painel acima para adicionar um sensor.",
            font=("Helvetica", 11),
            foreground="gray",
            justify="center",
        ).pack(expand=True)
        self.notebook.add(self._placeholder, text="  —  ")

    def _update_preview(self):
        self.id_preview_var.set(SENSOR_CLASSES[self.type_var.get()].peek_next_id())

    # ── Ações ────────────────────────────────────────────────────────────────

    def _add_sensor(self):
        host = self.host_var.get().strip()
        sensor_type = self.type_var.get()

        try:
            port = int(self.port_var.get().strip())
            sensor = SENSOR_CLASSES[sensor_type](
                sensor_id=None, broker_host=host, broker_port=port
            )
        except Exception as exc:
            messagebox.showerror("Erro de Conexão", str(exc), parent=self.root)
            return

        if self._placeholder:
            self.notebook.forget(self._placeholder)
            self._placeholder = None

        frame = SensorFrame(self.notebook, sensor, on_remove=self._remove_sensor)
        self.notebook.add(frame, text=f"  {sensor.sensor_id}  ")
        self.notebook.select(frame)
        self._frames[sensor.topic] = frame
        self._update_preview()

    def _remove_sensor(self, frame: SensorFrame):
        topic = frame.sensor.topic
        frame.sensor.close()
        self._frames.pop(topic, None)
        try:
            self.notebook.forget(frame)
        except tk.TclError:
            pass
        if not self._frames:
            self._show_placeholder()

    def run(self):
        self.root.mainloop()
        for frame in list(self._frames.values()):
            frame.sensor.close()
