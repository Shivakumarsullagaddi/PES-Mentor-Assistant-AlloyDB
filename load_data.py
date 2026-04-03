import pg8000
from google.cloud import bigquery
from google.cloud.alloydb.connector import Connector, IPTypes
import vertexai
from vertexai.language_models import TextEmbeddingModel

# CONFIG
PROJECT_ID = "developer-491706"
REGION = "us-central1"
ALLOYDB_CONN = f"projects/{PROJECT_ID}/locations/{REGION}/clusters/pes-university-cluster/instances/pes-university-instance"

# INITIALIZE VERTEX AI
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
    # This uses the Vertex AI User role you selected
    text = (text or "")[:3000]
    embeddings = model.get_embeddings([text])
    return embeddings[0].values

# 1. FETCH ALL DATA
query = f"SELECT * FROM `{PROJECT_ID}.pes_staff_dataset.pes_staff_info`"
rows = list(bq_client.query(query))
print(f"✅ Fetched {len(rows)} professors from BigQuery.")

# 2. CONNECT TO ALLOYDB
conn = get_conn()
cursor = conn.cursor()

# 3. CONCATENATE ALL COLUMNS & INSERT
for i, row in enumerate(rows):
    # We join ALL 14 columns: name, research, teaching, education, etc.
    # This ensures NO information is missed for the semantic search.
    full_metadata = " ".join([str(val) for val in row.values() if val is not None])
    
    emb = get_embedding(full_metadata)
    emb_str = "[" + ",".join(map(str, emb)) + "]"
    
    cursor.execute("""
        INSERT INTO staff_members
        (name, designation, department, campus, research, teaching, about,
         publications_journals, publications_conferences, education,
         mail, phone, responsibilities, image, embedding)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::vector)
    """, (
        row.get("name"), row.get("designation"), row.get("department"),
        row.get("campus"), row.get("research"), row.get("teaching"),
        row.get("about"), row.get("publications_journals"),
        row.get("publications_conferences"), row.get("education"),
        row.get("mail"), row.get("phone"), row.get("responsibilities"),
        row.get("image"), emb_str
    ))
    
    if (i + 1) % 10 == 0 or (i + 1) == len(rows):
        print(f"🚀 Ingested {i+1}/{len(rows)} professors...")

conn.commit()
cursor.close()
conn.close()
connector.close()
print("✨ Ingestion complete! All professors and all columns are now in AlloyDB.")
