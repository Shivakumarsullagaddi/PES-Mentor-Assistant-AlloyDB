import functions_framework
import pg8000
from google.cloud.alloydb.connector import Connector, IPTypes
import vertexai
from vertexai.language_models import TextEmbeddingModel
import json

# CONFIG
PROJECT_ID = "developer-491706"
REGION = "us-central1"
INSTANCE_NAME = f"projects/{PROJECT_ID}/locations/{REGION}/clusters/pes-university-cluster/instances/pes-university-instance"

@functions_framework.http
def semantic_search_professors(request):
    # Handle CORS
    if request.method == 'OPTIONS':
        return ('', 204, {'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Methods': 'POST', 'Access-Control-Allow-Headers': 'Content-Type'})

    request_json = request.get_json(silent=True)
    query = request_json.get('query')
    campus_filter = request_json.get('campus') 

    if not query:
        return (json.dumps({"error": "No query"}), 400)

    try:
        # AI Embedding Generation
        vertexai.init(project=PROJECT_ID, location=REGION)
        emb_model = TextEmbeddingModel.from_pretrained("text-embedding-004")
        query_emb = emb_model.get_embeddings([query])[0].values
        emb_str = "[" + ",".join(map(str, query_emb)) + "]"

        # Database Connection
        connector = Connector()
        conn = connector.connect(
            INSTANCE_NAME, "pg8000",
            user="postgres", password="alloydb", db="postgres",
            ip_type=IPTypes.PUBLIC
        )
        cursor = conn.cursor()
        
        # FIXED SQL: Explicitly cast parameters to TEXT and VECTOR
        # This solves the 42P18 "could not determine data type" error.
        sql = """
            SELECT name, designation, department, campus, 
                   LEFT(research, 800), LEFT(teaching, 800), LEFT(about, 800), 
                   LEFT(publications_journals, 800), LEFT(publications_conferences, 800), 
                   LEFT(education, 800), mail, phone, LEFT(responsibilities, 800), image
            FROM staff_members 
            WHERE (%s::TEXT IS NULL OR campus ILIKE %s::TEXT)
            ORDER BY embedding <=> %s::vector 
            LIMIT 3
        """
        campus_param = f"%{campus_filter}%" if campus_filter else None
        
        # Passing parameters to the casted placeholders
        cursor.execute(sql, (campus_filter, campus_param, emb_str))
        
        results = []
        for r in cursor.fetchall():
            results.append({
                "name": r[0] or "", "designation": r[1] or "", "department": r[2] or "", "campus": r[3] or "",
                "research": r[4] or "", "teaching": r[5] or "", "about": r[6] or "", 
                "publications_journals": r[7] or "", "publications_conferences": r[8] or "",
                "education": r[9] or "", "email": r[10] or "", "phone": r[11] or "", 
                "responsibilities": r[12] or "", "image": r[13] or ""
            })

        cursor.close()
        conn.close()
        connector.close()
        return (json.dumps(results), 200, {'Access-Control-Allow-Origin': '*', 'Content-Type': 'application/json'})

    except Exception as e:
        print(f"❌ [DB ERROR] {str(e)}")
        return (json.dumps({"error": str(e)}), 500)
