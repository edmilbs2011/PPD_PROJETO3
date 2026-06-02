from sensor.sensor import Sensor


class VelocidadeSensor(Sensor):
    sensor_type = "velocidade"
    unit = "km/h"
    default_min = 0.0
    default_max = 300.0
    id_prefix = "V"
