"""Gerenciador fixado no tipo Temperatura."""
from sensor.sensor_manager import SensorManager

if __name__ == "__main__":
    SensorManager(default_type="temperatura").run()
