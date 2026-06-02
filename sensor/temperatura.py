from sensor.sensor import Sensor


class TemperaturaSensor(Sensor):
    sensor_type = "temperatura"
    unit = "°C"
    default_min = -20.0
    default_max = 60.0
    id_prefix = "T"
