from __future__ import annotations

import json

from job_config import load_config
from job_graph import _connect_graph, build_job_graph


def main() -> None:
    config = load_config()
    graph = _connect_graph(config)
    before_nodes = graph.run("MATCH (n) RETURN count(n) AS n").evaluate()
    before_relationships = graph.run("MATCH ()-[r]->() RETURN count(r) AS r").evaluate()
    graph.run("MATCH (n) DETACH DELETE n")
    imported = build_job_graph(config)
    after_nodes = graph.run("MATCH (n) RETURN count(n) AS n").evaluate()
    after_relationships = graph.run("MATCH ()-[r]->() RETURN count(r) AS r").evaluate()
    print(
        json.dumps(
            {
                "before_nodes": before_nodes,
                "before_relationships": before_relationships,
                "after_nodes": after_nodes,
                "after_relationships": after_relationships,
                "imported": imported,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
