"""Generate researched questions once, or drain durable refill jobs continuously."""
import argparse
import json
import time

from dotenv import load_dotenv

from backend.refills import RefillService
from quizquest.database import Database
from quizquest.worlds import WORLD_BY_ID


def main():
    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--world", choices=list(WORLD_BY_ID), help="Research a fresh batch in this world")
    parser.add_argument("--difficulty", type=int, choices=[1, 2, 3], default=1)
    parser.add_argument("--age", type=int, choices=range(6, 16), default=10)
    args = parser.parse_args()
    service = RefillService(Database())
    if not service.configured:
        parser.error("Configure the AI provider. Free local mode uses QUIZQUEST_AI_PROVIDER=ollama; no API key is needed.")
    job = service.queue(args.world, args.difficulty, args.age) if args.world else None
    while True:
        worked = service.run_once()
        if args.once:
            if job and job.get("id"):
                result = service.job(job["id"])
                print(json.dumps(result))
                return 0 if result["state"] == "ready" else 1
            print("Processed queued work." if worked else "No queued work. Use --world space to research a fresh batch.")
            return 0
        if not worked:
            time.sleep(1)


if __name__ == "__main__":
    raise SystemExit(main())
