from sensor.sensor import Sensor
from sensor.temperatura import TemperaturaSensor
from sensor.umidade import UmidadeSensor
from sensor.velocidade import VelocidadeSensor

SENSOR_CLASSES: dict[str, type[Sensor]] = {
    "temperatura": TemperaturaSensor,
    "umidade": UmidadeSensor,
    "velocidade": VelocidadeSensor,
}

__all__ = [
    "Sensor",
    "TemperaturaSensor",
    "UmidadeSensor",
    "VelocidadeSensor",
    "SENSOR_CLASSES",
]
