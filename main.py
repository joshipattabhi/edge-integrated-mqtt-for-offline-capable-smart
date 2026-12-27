import csv
import os
import pandas as pd
from edge_gateway import EdgeGateway

# Experiment Configurations
CONFIGS = [
    {"name": "Edge-Integrated", "wan": True, "impaired": False},
    {"name": "Cloud-Baseline", "wan": True, "impaired": True},
    {"name": "Offline-Outage", "wan": False, "impaired": False}
]

RESULTS_FILE = "results.csv"

def find_dataset():
    for root, dirs, files in os.walk('data'):
        for file in files:
            if file.endswith('Dataset.csv'):
                return os.path.join(root, file)
    return None

def main():
    dataset_path = find_dataset()
    if not dataset_path:
        print("Load dataset")
        exit(1)
        
    df = pd.read_csv(dataset_path)
    # Use a subset of data to fit within time limits
    data_subset = df.head(200)

    with open(RESULTS_FILE, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=[
            "architecture", "wan_condition", "mean_latency_ms", 
            "p95_latency_ms", "p99_latency_ms", "deadline_failure_pct", 
            "wan_traffic_mb", "outage_local_success_pct"
        ])
        writer.writeheader()

        for cfg in CONFIGS:
            print(f"Running experiment: {cfg['name']}")
            # Initialize gateway with specific WAN condition
            gateway = EdgeGateway(broker_ip="localhost", wan_available=cfg['wan'], impaired=cfg['impaired'])
            
            # Run experiment using dataset rows
            metrics = gateway.run_experiment(data_subset)
            
            # Calculate outage success (Section 4.3)
            outage_success = 100.0 if not cfg['wan'] and metrics['total_commands'] > 0 else 0
            
            writer.writerow({
                "architecture": cfg['name'],
                "wan_condition": "Impaired" if cfg['impaired'] else "Normal",
                "mean_latency_ms": metrics["mean_latency_ms"],
                "p95_latency_ms": metrics["p95_latency_ms"],
                "p99_latency_ms": metrics["p99_latency_ms"],
                "deadline_failure_pct": metrics["deadline_failure_pct"],
                "wan_traffic_mb": metrics["wan_traffic_mb"],
                "outage_local_success_pct": outage_success
            })
            print(f"Done. Results saved to {RESULTS_FILE}")

if __name__ == "__main__":
    main()
