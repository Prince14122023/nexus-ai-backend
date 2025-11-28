import google.generativeai as genai
import os
from dotenv import load_dotenv

# API Key लोड करें
load_dotenv()
api_key = os.getenv("GOOGLE_API_KEY")
genai.configure(api_key=api_key)

print("🔍 Google के पास ये मॉडल्स उपलब्ध हैं:")
print("-" * 30)

try:
    for m in genai.list_models():
        if 'generateContent' in m.supported_generation_methods:
            print(f"✅ {m.name}")
except Exception as e:
    print(f"❌ Error: {e}")