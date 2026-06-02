from sensor.sensor import Sensor


class UmidadeSensor(Sensor):
    sensor_type = "umidade"
    unit = "%"
    default_min = 0.0
    default_max = 100.0
    id_prefix = "U"
