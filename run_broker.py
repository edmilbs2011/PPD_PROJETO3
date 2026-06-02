from broker.broker import Broker

if __name__ == "__main__":
    broker = Broker(host="localhost", port=5000)
    broker.start()
