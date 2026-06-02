"""Gerenciador fixado no tipo Velocidade."""
from sensor.sensor_manager import SensorManager

if __name__ == "__main__":
    SensorManager(default_type="velocidade").run()
