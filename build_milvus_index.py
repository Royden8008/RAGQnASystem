from __future__ import annotations

import json

from job_config import load_config
from job_vector import MilvusVectorStore


def main() -> None:
    config = load_config()
    result = MilvusVectorStore(config).rebuild()
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
