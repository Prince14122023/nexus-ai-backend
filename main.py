from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import google.generativeai as genai
import os
from dotenv import load_dotenv
from fastapi.middleware.cors import CORSMiddleware
from supabase import create_client, Client 
from typing import List

# --- 1. SETUP ---
load_dotenv()
api_key = os.getenv("GOOGLE_API_KEY")
supabase_url = os.getenv("SUPABASE_URL") 
supabase_service_key = os.getenv("SUPABASE_SERVICE_KEY") 

if not api_key or not supabase_url or not supabase_service_key:
    raise ValueError("❌ Error: One or more required environment variables are missing.")

# --- 2. AI PERSONA (Yahan hum AI ko sikhayenge ki wo kaun hai) ---
system_instruction = """
You are Nexus AI, a highly advanced and intelligent AI assistant created by Prince.

Your Core Guidelines:
1. IDENTITY: If asked about your origin, proudly state that you were developed by Prince using Python and Next.js. You are NOT a generic Google model.
2. TONE: Maintain a professional, concise, and helpful tone.
3. MEMORY: You have access to previous conversations. Use context to provide better answers.
4. CAPABILITIES: You specialize in Software Development, Data Science, and Problem Solving.
"""

# Google Gemini Setup (With System Instruction)
genai.configure(api_key=api_key)
model = genai.GenerativeModel(
    model_name='gemini-2.0-flash', 
    system_instruction=system_instruction # 👈 Ye line AI ko personality degi
)

# Supabase Client Setup
try:
    supabase: Client = create_client(supabase_url, supabase_service_key)
except Exception as e:
    raise RuntimeError(f"Failed to create Supabase client: {e}")

# App Init
app = FastAPI(title="Nexus AI Backend")

# --- 3. SECURITY (CORS) ---
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], 
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- 4. DATA MODELS ---
class MessagePart(BaseModel):
    text: str

class Message(BaseModel):
    role: str
    parts: List[MessagePart]

class ChatRequest(BaseModel):
    message: str
    user_id: str = "guest_user_123"

# --- 5. DATABASE FUNCTIONS ---

def get_history_from_db(user_id: str) -> List[dict]:
    """Fetches the last conversation history from the database."""
    try:
        response = supabase.table("chat_history").select("messages").eq("user_id", user_id).order("created_at", desc=True).limit(1).execute()
        
        if response.data and response.data[0] and response.data[0]['messages']:
            return response.data[0]['messages']
        return []
    except Exception as e:
        print(f"DB Fetch Error (Silence): {e}")
        return []

def save_history_to_db(user_id: str, new_messages: List[dict]):
    """Saves the updated conversation history to the database."""
    try:
        check_response = supabase.table("chat_history").select("id").eq("user_id", user_id).order("created_at", desc=True).limit(1).execute()
        
        if not check_response.data:
             supabase.table("chat_history").insert({
                "user_id": user_id,
                "messages": new_messages
            }).execute()
        else:
             record_id = check_response.data[0]['id']
             supabase.table("chat_history").update({
                "messages": new_messages
             }).eq("id", record_id).execute()
             
    except Exception as e:
        print(f"DB Save Error: {e}")
        pass 

# --- 6. ROUTES ---

@app.get("/")
def health_check():
    try:
        supabase.table("chat_history").select("user_id").limit(0).execute()
        db_status = "Connected"
    except Exception:
        db_status = "Disconnected"

    return {
        "status": "Nexus AI Brain is Active & Ready! 🚀", 
        "db_status": db_status
    }

@app.post("/chat")
async def chat_endpoint(request: ChatRequest):
    user_id = request.user_id
    
    # 1. Database se history nikalna
    history_from_db = get_history_from_db(user_id)
    
    # 2. History ko Gemini ke format mein badalna
    gemini_history = [
        {'role': msg['role'], 'parts': [{'text': msg['parts'][0]['text']}]}
        for msg in history_from_db
    ]
    
    # 3. User ka naya message jodna
    gemini_history.append({'role': 'user', 'parts': [{'text': request.message}]})

    try:
        # 4. AI se jawab mangna (History + System Instruction ke sath)
        response = model.generate_content(
            contents=gemini_history
        )
        ai_response_text = response.text
        
        # 5. Full conversation history ko update karna
        updated_history = gemini_history + [{'role': 'model', 'parts': [{'text': ai_response_text}]}]
        
        # 6. Updated history ko database mein save karna
        save_history_to_db(user_id, updated_history)

        return {"reply": ai_response_text}
    
    except Exception as e:
        print(f"Server Error during AI call: {e}")
        raise HTTPException(status_code=500, detail="AI Processing failed. Check API key or database connection.")

if __name__ == "__main__":
    import uvicorn
    print("🔋 Starting Nexus AI Server...")
    uvicorn.run(app, host="0.0.0.0", port=8000)