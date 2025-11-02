# Saathi + Supermemory — Prototype Repo

This document contains a ready-to-drop prototype repo for the Saathi hackathon project. It includes the FastAPI backend (Twilio webhook + Supermemory integration + SQLite logging + analytics script) and a minimal React caregiver dashboard (Vite) that reads mocked flags. Use this to run locally, demo, and modify for the hackathon.

---

## Repo layout (what's included)

```
saathi-supermemory-prototype/
├─ api/
│  ├─ main.py
│  ├─ supermemory_client.py
│  ├─ nlu.py
│  ├─ db.py
│  └─ twilio_utils.py
├─ analytics/
│  └─ compute_flags.py
├─ dashboard/
│  ├─ package.json
│  ├─ index.html
│  └─ src/
│     ├─ main.jsx
│     ├─ App.jsx
│     ├─ api.js
│     └─ components/Flags.jsx
├─ .env.example
├─ requirements.txt
├─ Dockerfile
└─ README.md
```

---

## Important
I placed **all code** for each file below. Do **not** copy pieces from this chat to other places — the full files are in this canvas and ready to copy/download.

---

## `api/main.py`

```python
from fastapi import FastAPI, Request
from .nlu import parse_intent
from .supermemory_client import add_memory, search_memory, delete_user_memories
from .db import init_db, log_interaction
from .twilio_utils import twiml_response

app = FastAPI()

@app.on_event("startup")
async def startup():
    await init_db()

@app.post("/webhook/twilio")
async def twilio_webhook(request: Request):
    form = await request.form()
    user = form.get("From")
    text = form.get("Body")
    parsed = await parse_intent(text)
    intent = parsed.get("intent")
    await log_interaction(user, "in", text, intent)
    if intent == "add_memory":
        metadata = parsed.get("entities", {})
        resp = await add_memory(user, text, metadata)
        doc_id = resp.get("id")
        await log_interaction(user, "out", "Got it — I'll remind you.", "ack", doc_id)
        await log_interaction(user, "system", "memory_created", None, doc_id)
        return twiml_response("Got it — I'll remind you.")
    elif intent == "query_memory":
        hits = await search_memory(user, text, top_k=3)
        items = hits.get("results", [])
        if not items:
            await log_interaction(user, "out", "I don't have that saved.", "reply_no_memory")
            return twiml_response("I don't have that saved. Want me to remember it?")
        top = items[0]
        content = top.get("content", "")
        reply = f"You told me: {content}"
        await log_interaction(user, "out", reply, "reply_memory", top.get("id"))
        return twiml_response(reply)
    elif intent == "forget":
        result = await delete_user_memories(user)
        await log_interaction(user, "out", "All your memories have been deleted.", "forget")
        return twiml_response("All your memories have been deleted.")
    else:
        await log_interaction(user, "out", "Sorry, I didn't get that. I can save reminders or answer when you ask 'When is my X?'", "clarify")
        return twiml_response("Sorry, I didn't get that. I can save reminders or answer when you ask 'When is my X?'")
```

---

## `api/supermemory_client.py`

```python
import os
import httpx

SM_KEY = os.getenv("SUPERMEMORY_API_KEY")
BASE = "https://api.supermemory.ai/v3"
headers = {"Authorization": f"Bearer {SM_KEY}", "Content-Type": "application/json"}

async def add_memory(user_id: str, text: str, metadata: dict):
    payload = {
        "content": text,
        "metadata": metadata,
        "containerTags": [f"user_{user_id}"]
    }
    async with httpx.AsyncClient() as client:
        r = await client.post(f"{BASE}/documents", json=payload, headers=headers, timeout=30)
    r.raise_for_status()
    return r.json()

async def search_memory(user_id: str, query: str, top_k: int = 3):
    payload = {"query": query, "top_k": top_k, "filters": {"containerTags": [f"user_{user_id}"]}}
    async with httpx.AsyncClient() as client:
        r = await client.post(f"{BASE}/search", json=payload, headers=headers, timeout=30)
    r.raise_for_status()
    return r.json()

async def delete_user_memories(user_id: str):
    async with httpx.AsyncClient() as client:
        r = await client.post(f"{BASE}/search", json={"query": "", "top_k": 1000, "filters": {"containerTags":[f"user_{user_id}"]}}, headers=headers)
        r.raise_for_status()
        docs = r.json().get("results", [])
        for d in docs:
            doc_id = d["id"]
            await client.delete(f"{BASE}/documents/{doc_id}", headers=headers)
    return {"deleted": len(docs)}
```

---

## `api/nlu.py`

```python
import os
import openai
openai.api_key = os.getenv("OPENAI_API_KEY")

INTENT_PROMPT = """
You are a simple intent parser. Input is a user message. Output a JSON with keys:
{"intent":"add_memory|query_memory|confirm|forget|other", "entities": { ... } }

Examples:
User: "Remind me to take my BP pill at 8am tomorrow"
Output: {"intent":"add_memory","entities":{"type":"medication","text":"take BP pill","time":"08:00","date":"2025-11-02"}}

User: "When is my pill?"
Output: {"intent":"query_memory","entities":{}}

User: "Forget my data"
Output: {"intent":"forget","entities":{}}

User: "{text}"
"""

async def parse_intent(text: str):
    prompt = INTENT_PROMPT.replace("{text}", text)
    resp = openai.ChatCompletion.create(
        model="gpt-4o-mini",
        messages=[{"role":"system","content":"You are an intent parser."},
                  {"role":"user","content":prompt}],
        temperature=0
    )
    answer = resp.choices[0].message.content.strip()
    try:
        import json
        return json.loads(answer)
    except Exception:
        txt = text.lower()
        if txt.startswith("remind") or "remind me" in txt:
            return {"intent":"add_memory","entities":{}}
        if "forget" in txt:
            return {"intent":"forget","entities":{}}
        if "when" in txt or "what time" in txt:
            return {"intent":"query_memory","entities":{}}
        return {"intent":"other","entities":{}}
```

---

## `api/db.py`

```python
import aiosqlite
DB_PATH = "saathi.db"

async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
        CREATE TABLE IF NOT EXISTS interactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT,
            direction TEXT,
            text TEXT,
            intent TEXT,
            memory_doc_id TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )""")
        await db.commit()

async def log_interaction(user_id, direction, text, intent=None, memory_doc_id=None):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT INTO interactions (user_id,direction,text,intent,memory_doc_id) VALUES (?,?,?,?,?)",
                         (user_id,direction,text,intent,memory_doc_id))
        await db.commit()
```

---

## `api/twilio_utils.py`

```python
from fastapi.responses import Response

def twiml_response(body_text: str):
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Response>
    <Message>{body_text}</Message>
</Response>"""
    return Response(content=xml, media_type="application/xml")
```

---

## `analytics/compute_flags.py`

```python
import aiosqlite
import asyncio
from collections import defaultdict

DB = "saathi.db"

async def compute():
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute("SELECT user_id, text, intent, timestamp FROM interactions ORDER BY timestamp DESC")
        rows = await cur.fetchall()
    by_user = defaultdict(list)
    for u,t,i,ts in rows:
        by_user[u].append((t,i,ts))
    flags = []
    for user, items in by_user.items():
        texts = [t for t,i,ts in items if i=="query_memory" or i=="other"]
        freq = {}
        for tt in texts:
            freq[tt] = freq.get(tt,0)+1
        repeats = sum(1 for v in freq.values() if v>=3)
        if repeats >= 1:
            flags.append({"user":user, "reason":"repeated queries", "evidence_count":repeats})
    print("Flags:", flags)

if __name__ == "__main__":
    asyncio.run(compute())
```

---

## Dashboard (React + Vite)

### `dashboard/package.json`

```json
{
  "name": "saathi-dashboard",
  "version": "0.0.0",
  "private": true,
  "scripts": {
    "dev": "vite",
    "build": "vite build",
    "preview": "vite preview"
  },
  "dependencies": {
    "react": "^18.2.0",
    "react-dom": "^18.2.0",
    "axios": "^1.4.0"
  },
  "devDependencies": {
    "vite": "^5.0.0",
    "@vitejs/plugin-react": "^4.0.0"
  }
}
```

---

### `dashboard/index.html`

```html
<!doctype html>
<html>
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>Saathi Caregiver Dashboard</title>
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.jsx"></script>
  </body>
</html>
```

---

### `dashboard/src/main.jsx`

```jsx
import React from 'react'
import { createRoot } from 'react-dom/client'
import App from './App'
import './index.css'

createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
)
```

---

### `dashboard/src/App.jsx`

```jsx
import React from 'react'
import Flags from './components/Flags'

export default function App(){
  return (
    <div style={{padding:20,fontFamily:'Arial, sans-serif'}}>
      <h1>Saathi — Caregiver Dashboard (Demo)</h1>
      <p>Mocked flags & evidence from prototype.</p>
      <Flags />
    </div>
  )
}
```

---

### `dashboard/src/api.js`

```javascript
// simple mocked API for hackathon demo
export async function fetchFlags(){
  // In production, call your backend (Cognito/JWT-protected)
  // For the hackathon demo we return static data
  return [
    {
      id: 'flag1',
      user: 'whatsapp:+14150001111',
      reason: 'repeated queries',
      evidence: [
        {ts:'2025-10-28T10:00:00Z', text:'When is my pill?'},
        {ts:'2025-10-28T10:02:00Z', text:'When is my pill?'},
        {ts:'2025-10-28T10:05:00Z', text:'When is my pill?'}
      ]
    },
    {
      id: 'flag2',
      user: 'whatsapp:+14150002222',
      reason: 'missed confirmations',
      evidence: [
        {ts:'2025-10-27T08:00:00Z', text:'Reminder sent: take BP pill'},
        {ts:'2025-10-27T20:00:00Z', text:'Reminder sent: take BP pill'}
      ]
    }
  ]
}
```

---

### `dashboard/src/components/Flags.jsx`

```jsx
import React, {useEffect, useState} from 'react'
import {fetchFlags} from '../api'

export default function Flags(){
  const [flags,setFlags] = useState([])
  useEffect(()=>{
    fetchFlags().then(setFlags)
  },[])

  if(!flags.length) return <div>Loading flags...</div>

  return (
    <div>
      {flags.map(f => (
        <div key={f.id} style={{border:'1px solid #ddd', padding:12, marginBottom:12, borderRadius:8}}>
          <div style={{display:'flex', justifyContent:'space-between'}}>
            <strong>{f.user}</strong>
            <span style={{color:'#c44'}}>{f.reason}</span>
          </div>
          <div style={{marginTop:8}}>
            <em>Evidence</em>
            <ul>
              {f.evidence.map((e, i)=>(<li key={i}><small>{e.ts} — {e.text}</small></li>))}
            </ul>
          </div>
          <div style={{marginTop:8}}>
            <button onClick={()=>alert('Mark reviewed (demo)')}>Mark Reviewed</button>
            <button onClick={()=>alert('Message caregiver (demo)')} style={{marginLeft:8}}>Message Caregiver</button>
          </div>
        </div>
      ))}
    </div>
  )
}
```

---

## `.env.example`

```
OPENAI_API_KEY=sk-...
SUPERMEMORY_API_KEY=sm-...
TWILIO_ACCOUNT_SID=AC...
TWILIO_AUTH_TOKEN=...
TWILIO_WHATSAPP_FROM=whatsapp:+1415XXXXXXX
HOST_URL=https://your-ngrok-url.ngrok.io
```

---

## `requirements.txt`

```
fastapi
uvicorn
httpx
python-dotenv
twilio
openai
aiosqlite
```

---

## `Dockerfile`

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY api ./api
EXPOSE 8000
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

---

## `README.md` (quick start)

```markdown
# Saathi + Supermemory (Prototype)

## Quick start (local hackathon dev)

1. Copy `.env.example` to `.env` and fill secrets (OpenAI, Supermemory, Twilio).
2. Create virtualenv and install deps:
   ```bash
   python -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
3. Start FastAPI app:
   ```bash
   uvicorn api.main:app --reload --port 8000
   ```
4. Start ngrok to expose the server:
   ```bash
   ngrok http 8000
   ```
   Copy the https URL and set it as your Twilio sandbox webhook for incoming messages: `${NGROK_URL}/webhook/twilio`.
5. Start the demo dashboard:
   ```bash
   cd dashboard
   npm install
   npm run dev
   ```
6. Demo flow:
   - In WhatsApp (Twilio sandbox), send: `Remind me to take my BP pill at 8am tomorrow`
   - Ask: `When is my pill?` — Saathi should recall.
   - Ask: `Forget my data` — Saathi should delete stored memories.
```

---

## Next steps & notes
- The dashboard uses mocked flags for the hackathon demo. Replace the mocked `fetchFlags` with a real API that reads flagged records from your backend.
- For production use: swap SQLite for DynamoDB and implement proper auth on the dashboard (Cognito/JWT).
- Implement scheduled flagging using a Lambda or cron job that runs `analytics/compute_flags.py` logic against your interaction table.

---

## Licensing & attribution
You may use this code under MIT for hackathon/demo purposes. Replace API keys and secrets before running.

---

Good luck — the repo is ready. You can copy files from this canvas into your local machine, or tell me to export them as a zip and I’ll generate downloadable artifacts next.

