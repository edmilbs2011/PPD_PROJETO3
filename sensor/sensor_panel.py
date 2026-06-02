import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
from datetime import datetime
from sensor.sensor import Sensor


class SensorControlPanel(ttk.Frame):
    """
    Painel de controle reutilizável para qualquer instância de Sensor.

    Contém: display de leitura atual, entrada de novo valor,
    configuração de limites e log de alertas enviados.

    Usado tanto por SensorApp (janela standalone) quanto por
    SensorFrame (aba no SensorManager).
    """

    def __init__(self, parent, sensor: Sensor):
        super().__init__(parent)
        self.sensor = sensor
        self._build()

    def _build(self):
        # ── Leitura atual ───────────────────────────────────────────────────
        disp = ttk.Frame(self)
        disp.pack(pady=4)
        ttk.Label(disp, text="Leitura Atual:", font=("Helvetica", 10)).pack()
        self.value_var = tk.StringVar(value=f"0.00 {self.sensor.unit}")
        self.value_lbl = tk.Label(
            disp,
            textvariable=self.value_var,
            font=("Helvetica", 32, "bold"),
            fg="#1a6e1a",
            width=12,
            anchor="center",
        )
        self.value_lbl.pack()

        # ── Controles ───────────────────────────────────────────────────────
        ctrl = ttk.LabelFrame(self, text="Controle", padding=8)
        ctrl.pack(fill="x", pady=6)

        ttk.Label(ctrl, text=f"Novo Valor ({self.sensor.unit}):").grid(
            row=0, column=0, sticky="w"
        )
        self.new_value_var = tk.DoubleVar(value=0.0)
        ttk.Entry(ctrl, textvariable=self.new_value_var, width=12).grid(
            row=0, column=1, padx=4
        )
        ttk.Button(ctrl, text="Definir", command=self._set_value).grid(
            row=0, column=2, padx=4
        )

        ttk.Separator(ctrl, orient="horizontal").grid(
            row=1, column=0, columnspan=3, sticky="ew", pady=6
        )

        ttk.Label(ctrl, text=f"Limite Mínimo ({self.sensor.unit}):").grid(
            row=2, column=0, sticky="w"
        )
        self.min_var = tk.StringVar(value=str(self.sensor.default_min))
        ttk.Entry(ctrl, textvariable=self.min_var, width=12).grid(row=2, column=1, padx=4)

        ttk.Label(ctrl, text=f"Limite Máximo ({self.sensor.unit}):").grid(
            row=3, column=0, sticky="w", pady=(4, 0)
        )
        self.max_var = tk.StringVar(value=str(self.sensor.default_max))
        ttk.Entry(ctrl, textvariable=self.max_var, width=12).grid(
            row=3, column=1, padx=4, pady=(4, 0)
        )

        ttk.Button(ctrl, text="Aplicar Limites", command=self._apply_limits).grid(
            row=4, column=0, columnspan=3, pady=(8, 0)
        )
        self.limits_lbl = ttk.Label(
            ctrl,
            text=(
                f"Limites: Min={self.sensor.min_limit}{self.sensor.unit}"
                f"  Max={self.sensor.max_limit}{self.sensor.unit}"
            ),
            foreground="#555",
        )
        self.limits_lbl.grid(row=5, column=0, columnspan=3, pady=(2, 0))

        # ── Log ─────────────────────────────────────────────────────────────
        log_frame = ttk.LabelFrame(self, text="Log de Alertas Enviados", padding=4)
        log_frame.pack(fill="both", expand=True, pady=(4, 0))
        self.log = scrolledtext.ScrolledText(log_frame, height=7, state="disabled")
        self.log.pack(fill="both", expand=True)
        # Tags configuradas uma única vez na criação do widget
        self.log.tag_config("alert", foreground="red", font=("Helvetica", 9, "bold"))
        self.log.tag_config("info", foreground="#444", font=("Helvetica", 9))

    # ── Ações ────────────────────────────────────────────────────────────────

    def _set_value(self):
        try:
            value = float(self.new_value_var.get())
        except (ValueError, tk.TclError):
            messagebox.showerror("Erro", "Informe um número válido.", parent=self)
            return

        alert = self.sensor.set_value(value)
        if alert:
            self.value_lbl.configure(fg="red")
            self.value_var.set(f"⚠ {value:.2f} {self.sensor.unit}")
            self._log(f"ALERTA: {alert}", alert=True)
        else:
            self.value_lbl.configure(fg="#1a6e1a")
            self.value_var.set(f"{value:.2f} {self.sensor.unit}")

    def _apply_limits(self):
        try:
            lo = float(self.min_var.get()) if self.min_var.get().strip() else None
            hi = float(self.max_var.get()) if self.max_var.get().strip() else None
        except ValueError:
            messagebox.showerror("Erro", "Informe valores numéricos.", parent=self)
            return
        self.sensor.set_limits(lo, hi)
        label = f"Limites: Min={lo}{self.sensor.unit}  Max={hi}{self.sensor.unit}"
        self.limits_lbl.configure(text=label, foreground="#333")
        self._log(f"Limites atualizados → {label}")

    def _log(self, msg: str, alert: bool = False) -> None:
        ts = datetime.now().strftime("%H:%M:%S")
        self.log.configure(state="normal")
        self.log.insert("end", f"[{ts}] {msg}\n", "alert" if alert else "info")
        self.log.see("end")
        self.log.configure(state="disabled")
