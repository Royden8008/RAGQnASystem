from __future__ import annotations

import json

from job_config import load_config
from job_graph import build_job_graph


def main() -> None:
    config = load_config()
    result = build_job_graph(config)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
