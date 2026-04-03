# PES Mentor Recommendation System - Technical Documentation

**Objective:** Build a semantic recommendation system for PES University using AlloyDB, Vertex AI Embeddings, and conversational agents.

---

## 🛠 Infrastructure Setup

### 1. APIs Enabled
Managed the infrastructure by enabling the following core Google Cloud services:
```bash
gcloud services enable \
  aiplatform.googleapis.com \
  alloydb.googleapis.com \
  cloudfunctions.googleapis.com \
  run.googleapis.com \
  servicenetworking.googleapis.com \
  compute.googleapis.com
```

### 2. Networking (VPC Setup)
Established a private connection between the default VPC and Google Service Networking:
```bash
gcloud compute addresses create alloydb-private-ip-range \
  --global --purpose=VPC_PEERING --prefix-length=24 --network=default

gcloud services vpc-peerings connect \
  --service=servicenetworking.googleapis.com \
  --ranges=alloydb-private-ip-range \
  --network=default
```

### 3. AlloyDB Configuration
Created the "Brain" of the project with vector search capabilities.
- **Cluster ID:** `pes-university-cluster`
- **Instance ID:** `pes-university-instance`
- **Region:** `us-central1`
- **Database Version:** PostgreSQL 15
- **Machine Type:** `2 vCPU, 16 GB RAM`

**Security Update (Public IP & Complexity):**
To enable seamless Cloud Shell connectivity, we activated Public IP with strict password complexity:
```bash
gcloud alloydb instances update pes-university-instance \
  --cluster=pes-university-cluster \
  --region=us-central1 \
  --assign-inbound-public-ip=ASSIGN_IPV4 \
  --database-flags=password.enforce_complexity=on
```
> [!IMPORTANT]
> **Public IP Address:** `34.28.215.242`

---

## 🗄 Database Initialization
Connected via AlloyDB Studio and ran the following setup:

### Extensions
Enabled `vector` for semantic search and `google_ml_integration` to call Vertex AI models directly from SQL.
```sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS google_ml_integration CASCADE;
```

### Schema (staff_members Table)
```sql
CREATE TABLE staff_members (
    professor_id SERIAL PRIMARY KEY,
    name TEXT,
    designation TEXT,
    department TEXT,
    campus TEXT,
    research TEXT,
    teaching TEXT,
    about TEXT,
    publications_journals TEXT,
    publications_conferences TEXT,
    education TEXT,
    mail TEXT,
    phone TEXT,
    responsibilities TEXT,
    image TEXT,
    embedding VECTOR(768)
);

-- HNSW Index for sub-millisecond search performance
CREATE INDEX ON staff_members USING hnsw (embedding vector_cosine_ops);
```

---

## 🧠 Data Ingestion (`load_data.py`)
This script reads from **BigQuery**, generates **768-dimensional embeddings** using `text-embedding-004`, and inserts them into AlloyDB.

**Key Design Choice:** Concatenated ALL 14 columns into the embedding string for 100% semantic accuracy.

```python
import pg8000
from google.cloud import bigquery
from google.cloud.alloydb.connector import Connector, IPTypes
import vertexai
from vertexai.language_models import TextEmbeddingModel

# CONFIG
PROJECT_ID = "developer-491706"
REGION = "us-central1"
ALLOYDB_CONN = f"projects/{PROJECT_ID}/locations/{REGION}/clusters/pes-university-cluster/instances/pes-university-instance"

# INITIALIZE
vertexai.init(project=PROJECT_ID, location=REGION)
model = TextEmbeddingModel.from_pretrained("text-embedding-004")
bq_client = bigquery.Client(project=PROJECT_ID)
connector = Connector()

def get_conn():
    return connector.connect(
        ALLOYDB_CONN, "pg8000",
        user="postgres", password="alloydb", db="postgres",
        ip_type=IPTypes.PUBLIC
    )

def get_embedding(text):
    text = (text or "")[:3000]
    return model.get_embeddings([text])[0].values

# FETCH AND INGEST (Simplified)
# ... Loop through BQ rows, generate embroidery, and INSERT to staff_members ...
```

---

## 🚀 Semantic Search Tool (`main.py`)
The tool the AI Agent uses to talk to the database.

**Features:**
- Real-time Embedding Generation.
- HNSW-accelerated Search.
- Full Metadata return (14 columns) for Agent reasoning.

```python
@functions_framework.http
def semantic_search_professors(request):
    # Handles query and optional campus filtering
    # Returns 14 columns for Agent's designing part
    ...
```

---

## 🏗 Architectural Evolution: The BigQuery Pivot

After successfully building the AlloyDB prototype, we made a strategic decision to migrate the "Brain" of the system to **BigQuery Vector Search**. 

### 🛑 Why we moved away from AlloyDB:
1.  **High Idle Cost:** AlloyDB requires a running instance (2 vCPU minimum), which persists costs even when students aren't searching.
2.  **Token Bloat:** The 14 detailed columns returned directly from AlloyDB hit LLM context limits (8,192 tokens) too quickly.
3.  **VPC Complexity:** The need for private IP peering added significant infrastructure overhead for a relatively small dataset.

### ✅ Why we are moving to BigQuery:
1.  **Serverless (Zero Idle Cost):** We only pay when a search is executed. This makes it 90%+ cheaper for university budgets.
2.  **SQL Power + Function Tags:** BigQuery allows the Agent to use "Smart Tools" (Function Tags) to perform complex logic (e.g., "Find all professors at RR campus who have >5 journal publications").
3.  **Native Vector Search:** BigQuery now handles embeddings (`ARRAY<FLOAT64>`) and cosine similarity (`VECTOR_SEARCH`) directly inside a standard SQL query.

---

## 🧠 Phase 2: Memory & "Smart Gears"
In our new architecture, the Agent will have **Long-Term Memory** via a dedicated `interactions` table in BigQuery. This allows the system to "learn" what students are looking for most and improve recommendations over time.

---
*Documentation updated for Phase 2 Migration - Shivakumar (PES University)*
