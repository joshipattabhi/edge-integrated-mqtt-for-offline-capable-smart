# Edge-Integrated MQTT Prototype Evaluation

This code implements the occupancy and climate control algorithms described in the paper to measure MQTT latency and offline reliability.

## Hardware Requirements
1. **Raspberry Pi 5**: Acts as the Edge Gateway (runs `edge_gateway.py` and `main.py`).
2. **ESP32 Nodes (x2)**: One configured as a Sensor Node, one as an Actuator Node (runs `esp32_node.py`).
3. **MQTT Broker**: Mosquitto installed on the Raspberry Pi.

## Installation
1. **Gateway**:
   - Install Python 3.11+.
   - Install dependencies: `pip install -r requirements.txt`.
   - Install Mosquitto: `sudo apt install mosquitto mosquitto-clients`.
2. **ESP32**:
   - Flash MicroPython firmware to the ESP32s.
   - Upload `esp32_node.py` to both nodes.

## Running the Experiment
1. Start the Mosquitto broker on the Raspberry Pi.
2. Update the `broker_ip` in `esp32_node.py` to the Raspberry Pi's IP address.
3. Run `esp32_node.py` on the Sensor ESP32 (set role to "sensor").
4. Run `esp32_node.py` on the Actuator ESP32 (set role to "actuator").
5. On the Raspberry Pi, run the main experiment:
   ```bash
   python main.py
   ```
6. The program will run three 10-minute scenarios: Edge-Integrated (Normal WAN), Cloud-Baseline (Simulated Impairment), and Offline-Outage.

## Results
The results are written to `results.csv`. 
- **Table 2 Data**: Use `mean_latency_ms`, `p95_latency_ms`, `p99_latency_ms`, and `deadline_failure_pct`.
- **Table 3 Data**: Use `wan_traffic_mb` and `outage_local_success_pct`.
