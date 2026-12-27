import time
import json
import paho.mqtt.client as mqtt

# Configuration from paper
SAMPLING_INTERVAL = 5  # seconds
Q_MAX = 2000

class IoTNode:
    def __init__(self, client_id, broker_ip="localhost", role="sensor"):
        self.role = role
        self.client_id = client_id
        self.queue = []
        
        try:
            self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION1, client_id)
        except AttributeError:
            self.client = mqtt.Client(client_id)
            
        self.client.on_message = self.on_message_wrapper
        self.client.connect(broker_ip, 1883)
        
        if role == "actuator":
            self.client.subscribe("home/room1/control")
        
    def on_message_wrapper(self, client, userdata, msg):
        self.on_command(msg.topic, msg.payload)

    def get_telemetry(self, row):
        # Map CSV row to telemetry: ,location,behaviour,temperature,humidity,noise_db,light_intensity,motion_level
        return {
            "p": 1 if float(row['motion_level']) > 5 else 0,
            "m": 1 if float(row['motion_level']) > 8 else 0,
            "l": float(row['light_intensity']),
            "t": float(row['temperature']),
            "h": float(row['humidity']),
            "ts": time.time()
        }

    def publish_telemetry(self, row, critical=False):
        data = self.get_telemetry(row)
        data["critical"] = critical
        msg = json.dumps(data)
        
        try:
            self.client.publish(f"home/room1/state", msg, qos=1)
        except:
            # Bounded local queue (Eq 7)
            if len(self.queue) < Q_MAX:
                self.queue.append(msg)
            elif not critical:
                self.queue.pop(0) # Discard oldest routine
                self.queue.append(msg)

    def on_command(self, topic, msg):
        if self.role != "actuator":
            return
        # Actuator logic (Section 4.5)
        data = json.loads(msg)
        # Simulate physical actuation
        ack = {"key": data["key"], "status": "ok", "ts": time.time()}
        self.client.publish("home/room1/ack", json.dumps(ack))
