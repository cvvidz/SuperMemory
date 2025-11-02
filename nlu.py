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
