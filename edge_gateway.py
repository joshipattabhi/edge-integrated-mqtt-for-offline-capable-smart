import paho.mqtt.client as mqtt
import time
import json
import numpy as np
from collections import deque

# Constants from Paper
K_H = 120  # Holdover samples
LAMBDA_R = 150  # Lux threshold
T_OCC_HEAT = 21.0
T_OCC_COOL = 24.0
T_UNOCC_HEAT = 17.0
T_UNOCC_COOL = 27.0
DT_ON = 1.0
DT_OFF = 0.2
K_S = 60  # Summary interval
DEADLINE = 2.0  # Seconds
Q_MAX = 2000

class EdgeGateway:
    def __init__(self, broker_ip, wan_available=True, impaired=False):
        try:
            self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION1, "EdgeGateway")
        except AttributeError:
            self.client = mqtt.Client("EdgeGateway")
            
        self.broker_ip = broker_ip
        self.wan_available = wan_available
        self.impaired = impaired
        
        # State tracking
        self.room_state = {"p": 0, "m": 0, "l": 0, "t": 20.0, "h": 0}
        self.k_last_presence = 0
        self.k_last_summary = 0
        self.v_last_reported = {"t": 0, "h": 0}
        self.u_c_prev = 0
        self.sample_idx = 0
        self.uplink_queue = deque(maxlen=Q_MAX)
        
        # Metrics
        self.latencies = []
        self.deadline_failures = 0
        self.total_commands = 0
        self.wan_bytes = 0
        self.pending_commands = {}

    def update_occupancy(self):
        # Eq (2)
        presence = self.room_state["p"] == 1 or self.room_state["m"] == 1
        if presence:
            self.k_last_presence = self.sample_idx
        
        holdover = 1 if (self.sample_idx - self.k_last_presence) < K_H else 0
        return max(self.room_state["p"], self.room_state["m"], holdover)

    def compute_controls(self, occ):
        # Eq (3) Lighting
        u_l = occ * (1 if self.room_state["l"] < LAMBDA_R else 0)
        
        # Eq (4) & (5) Climate
        t_star_heat = T_OCC_HEAT if occ else T_UNOCC_HEAT
        t_star_cool = T_OCC_COOL if occ else T_UNOCC_COOL
        temp = self.room_state["t"]
        
        if temp <= (t_star_heat - DT_ON): u_c = 1
        elif temp >= (t_star_cool + DT_ON): u_c = -1
        elif abs(temp - t_star_heat) <= DT_OFF or abs(temp - t_star_cool) <= DT_OFF: u_c = 0
        else: u_c = self.u_c_prev
        
        return u_l, u_c

    def on_message(self, client, userdata, msg):
        if self.impaired:
            time.sleep(0.02) # Simulate network latency
            
        payload = json.loads(msg.payload)
        
        if msg.topic == "home/room1/state":
            self.sample_idx += 1
            self.room_state.update(payload)
            occ = self.update_occupancy()
            u_l, u_c = self.compute_controls(occ)
            self.u_c_prev = u_c
            
            # Algorithm 1: Command logic
            key = f"cmd_{time.time_ns()}"
            cmd = {"key": key, "u_l": u_l, "u_c": u_c}
            self.pending_commands[key] = time.perf_counter()
            self.client.publish("home/room1/control", json.dumps(cmd))
            self.total_commands += 1
            
            # Eq (6) Uplink Filter
            critical = payload.get("critical", False)
            temp_diff = abs(self.room_state["t"] - self.v_last_reported["t"])
            if critical or temp_diff > 0.5 or (self.sample_idx - self.k_last_summary) >= K_S:
                self.manage_uplink(msg.payload)
                self.v_last_reported["t"] = self.room_state["t"]
                self.k_last_summary = self.sample_idx

        elif msg.topic == "home/room1/ack":
            key = payload["key"]
            if key in self.pending_commands:
                latency = time.perf_counter() - self.pending_commands[key]
                self.latencies.append(latency)
                if latency > DEADLINE:
                    self.deadline_failures += 1
                del self.pending_commands[key]

    def manage_uplink(self, data):
        # Eq (7) Bounded Queue
        if self.wan_available:
            self.wan_bytes += len(data)
        else:
            self.uplink_queue.append(data)

    def run_experiment(self, dataset_rows):
        from esp32_node import IoTNode
        sensor = IoTNode("sensor_node", self.broker_ip, role="sensor")
        actuator = IoTNode("actuator_node", self.broker_ip, role="actuator")
        
        try:
            self.client.on_message = self.on_message
            self.client.connect(self.broker_ip, 1883)
            self.client.subscribe("home/room1/state")
            self.client.subscribe("home/room1/ack")
            
            for _, row in dataset_rows.iterrows():
                sensor.publish_telemetry(row)
                # Process events across all clients
                for _ in range(10):
                    self.client.loop(0.001)
                    sensor.client.loop(0.001)
                    actuator.client.loop(0.001)
        finally:
            self.client.disconnect()
            sensor.client.disconnect()
            actuator.client.disconnect()
            
        return self.report_metrics()

    def report_metrics(self):
        l_ms = [l * 1000 for l in self.latencies]
        return {
            "mean_latency_ms": np.mean(l_ms) if l_ms else 0,
            "p95_latency_ms": np.percentile(l_ms, 95) if l_ms else 0,
            "p99_latency_ms": np.percentile(l_ms, 99) if l_ms else 0,
            "deadline_failure_pct": (self.deadline_failures / self.total_commands * 100) if self.total_commands else 0,
            "wan_traffic_mb": self.wan_bytes / (1024 * 1024),
            "total_commands": self.total_commands
        }
