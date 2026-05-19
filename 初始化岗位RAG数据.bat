@echo off
cd /d D:\yanjiusheng\LLM\RAGQnASystem\RAGQnASystem-main

echo [1/4] Starting Neo4j...
docker start ragqna-neo4j

echo [2/4] Starting Milvus...
docker start milvus-etcd milvus-minio milvus-standalone

echo [3/4] Resetting Neo4j and building job graph...
D:\anaconda3\envs\RAGQnASystem\python.exe reset_job_graph.py

echo [4/4] Building Milvus vector index...
D:\anaconda3\envs\RAGQnASystem\python.exe build_milvus_index.py

pause
