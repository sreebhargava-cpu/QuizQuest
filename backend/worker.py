"""Run one batch or maintain a ready-to-review pool on a schedule."""
import argparse
import json
import logging
import os
import time
from importlib.resources import files
from pathlib import Path

from dotenv import load_dotenv

from backend.ai import BatchPipeline, OpenAIProvider
from quizquest.database import Database


def main():
    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--facts", type=Path, help="Operator-reviewed JSON fact catalogue")
    args = parser.parse_args()
    provider = OpenAIProvider()
    db = Database()
    try:
        while True:
            source = args.facts.read_text(encoding="utf-8") if args.facts else files("quizquest").joinpath("data/facts.json").read_text(encoding="utf-8")
            try:
                print(json.dumps(BatchPipeline(db, provider).refill(json.loads(source), size=max(1, min(32, int(os.getenv("QUIZQUEST_BATCH_SIZE", "8")))), target=int(os.getenv("QUIZQUEST_POOL_TARGET", "30")))), flush=True)
            except Exception as exc:
                # Do not print request headers, credentials, or remote error bodies.
                logging.error("Generation failed (%s); existing question pool is still available", type(exc).__name__)
                if args.once:
                    return 1
            if args.once:
                return 0
            time.sleep(max(60, int(os.getenv("QUIZQUEST_WORKER_INTERVAL", "900"))))
    finally:
        provider.close()


if __name__ == "__main__":
    raise SystemExit(main())
