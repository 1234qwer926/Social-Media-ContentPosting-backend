import httpx
import os
import json
from typing import Dict

PERPLEXITY_API_KEY = os.getenv("PERPLEXITY_API_KEY")

async def get_formatted_content(post_text: str) -> Dict[str, str]:
    """Calls Perplexity API to format the content for all 5 platforms."""
    prompt = f"""
    You are an expert social media manager. I have a recent news post:
    "{post_text}"

    Format this news specifically for each of these 5 platforms:
    1. telegram (engaging, emojis, concise)
    2. instagram (trendy, direct, emojis)
    3. discord (gamer/tech friendly, markdown formatting)
    4. threads (short, conversational, thought-provoking)
    5. whatsapp (clear, informative, easy to read, bullet points if needed)

    Return EXACTLY a JSON dictionary where keys are 'telegram', 'instagram', 'discord', 'threads', 'whatsapp', and values are the formatted strings. Do not include any HTML tags or markdown backticks around the JSON. Look perfectly like raw JSON.
    """
    
    headers = {
        "Authorization": f"Bearer {PERPLEXITY_API_KEY}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "model": "sonar", 
        "messages": [
            {"role": "system", "content": "You are a helpful assistant that outputs ONLY raw, valid JSON. Not markdown wrapped."},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.2
    }
    
    try:
         async with httpx.AsyncClient() as client:
             response = await client.post("https://api.perplexity.ai/chat/completions", json=payload, headers=headers, timeout=60.0)
             response.raise_for_status()
             data = response.json()
             result_text = data["choices"][0]["message"]["content"]
             
             if result_text.startswith("```json"):
                 result_text = result_text[7:-3]
             elif result_text.startswith("```"):
                 result_text = result_text[3:-3]
                 
             variants = json.loads(result_text.strip())
             return variants
    except Exception as e:
         print(f"Error calling Perplexity: {e}")
         base_fallback = f"Update:\n{post_text}"
         return {
             "telegram": base_fallback,
             "instagram": base_fallback,
             "discord": base_fallback,
             "threads": base_fallback,
             "whatsapp": base_fallback
         }
