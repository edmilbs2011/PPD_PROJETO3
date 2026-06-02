"""Gerenciador fixado no tipo Umidade."""
from sensor.sensor_manager import SensorManager

if __name__ == "__main__":
    SensorManager(default_type="umidade").run()
