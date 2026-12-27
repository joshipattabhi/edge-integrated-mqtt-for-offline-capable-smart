# replaces paho-mqtt and umqtt.simple for this offline run only
import json
import time

class Bus:
    def __init__(self):
        self.subs = {}
        self.latency = 0
    def clear(self):
        self.subs = {}
        self.latency = 0
    def subscribe(self, topic, client):
        if topic not in self.subs: self.subs[topic] = []
        if client not in self.subs[topic]:
            self.subs[topic].append(client)
    def publish(self, topic, msg, sender_id):
        if self.latency > 0:
            time.sleep(min(self.latency, 0.1))
        if topic in self.subs:
            for client in self.subs[topic]:
                if client.client_id != sender_id:
                    client._receive(topic, msg)

_bus = Bus()

class MQTTClient: # For umqtt.simple
    def __init__(self, client_id, broker_ip=None):
        self.client_id = client_id
        self.callback = None
    def connect(self, *args): pass
    def subscribe(self, topic): _bus.subscribe(topic, self)
    def set_callback(self, cb): self.callback = cb
    def publish(self, topic, msg, qos=0):
        _bus.publish(topic, msg, self.client_id)
    def _receive(self, topic, msg):
        if self.callback:
            self.callback(topic, msg)
    def check_msg(self): pass

class Client: # For paho.mqtt.client
    def __init__(self, client_id):
        self.client_id = client_id
        self.on_message = None
    def connect(self, *args): pass
    def subscribe(self, topic): _bus.subscribe(topic, self)
    def publish(self, topic, msg, qos=0):
        _bus.publish(topic, msg, self.client_id)
    def _receive(self, topic, msg):
        if self.on_message:
            class Obj: pass
            m = Obj(); m.topic = topic; m.payload = msg.encode() if isinstance(msg, str) else msg
            self.on_message(self, None, m)
    def loop_start(self): pass
    def loop_stop(self): pass
