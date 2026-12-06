"""Stage 1: validate the local foundation, without external API calls."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))

def check(condition, message):
    if not condition:
        raise ValueError(message)

def smoke_test():
    infra = read_json("infrastructure.json")
    check(len(infra["agents"]) == 2, "Expected two agent slots")
    check(not infra["paid_api_enabled"] and not infra["scheduler_enabled"], "Live execution must be disabled")
    for agent in infra["agents"]:
        cfg = read_json(agent["config"])
        check(not agent["live_enabled"], "Live agent must be disabled")
        if agent["configured"]:
            check(sum(cfg["evaluation"]["weights"].values()) == 100, "Weights must sum to 100")
            prompt = ROOT / agent["config"]
            check((prompt.parent / cfg["system_prompt_file"]).is_file(), "Missing system prompt")
            check(cfg["research"]["target_countries"], "Missing target countries")
            check(not cfg["api_budget"]["user_approved"], "Paid budget not approved for this stage")
            check(not cfg["execution"]["automatic_scheduler_enabled"], "Schedule must remain disabled")
            print(f"PASS: {agent['id']} configuration; {len(cfg['research']['target_countries'])} countries")
        else:
            check(not cfg["enabled"], "Unconfigured agent must stay disabled")
            print(f"PASS: {agent['id']} reserved, disabled")
    print("SMOKE TEST PASSED | No external APIs called | No AI charges")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--smoke-test", action="store_true", required=True)
    parser.parse_args()
    smoke_test()

if __name__ == "__main__":
    main()
