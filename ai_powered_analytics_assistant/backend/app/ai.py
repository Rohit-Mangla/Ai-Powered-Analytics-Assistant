import httpx
from app.config import settings

def answer_question(question: str, facts: dict) -> str:
    if not settings.groq_api_key.strip():
        return "AI provider is not configured. Add GROQ_API_KEY."
    try:
        response = httpx.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {settings.groq_api_key.strip()}"},
            json={
                "model": settings.groq_model,
                "temperature": 0,
                "messages": [
                    {"role": "system", "content": "You are a careful data analyst. Use only the supplied dataset facts. "
                     "Never claim to run SQL or change data. Say when information is insufficient."},
                    {"role": "user", "content": f"Dataset facts: {facts}\nQuestion: {question}"},
                ],
            },
            timeout=60,
        )
        if response.status_code != 200:
            print("Groq error:", response.status_code, response.text, flush=True)
            return f"AI service error: Groq returned {response.status_code}. Check the logs."
        return response.json()["choices"][0]["message"]["content"]
    except Exception as exc:
        print("Groq error:", repr(exc), flush=True)
        return f"AI service error: {type(exc).__name__}. Check the logs."