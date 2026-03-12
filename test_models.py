import os
from dotenv import load_dotenv
from huggingface_hub import InferenceClient

load_dotenv()
token = os.getenv("HF_API_TOKEN")

models = [
    "mistralai/Mixtral-8x7B-Instruct-v0.1",
    "Qwen/Qwen2.5-72B-Instruct",
    "meta-llama/Meta-Llama-3-8B-Instruct",
    "HuggingFaceH4/zephyr-7b-beta",
    "microsoft/Phi-3.5-mini-instruct",
    "google/gemma-2-2b-it",
]

for m in models:
    try:
        client = InferenceClient(model=m, token=token)
        response = client.chat_completion(
            messages=[{"role": "user", "content": "Return only JSON: {\"greeting\": \"hello\"}"}],
            max_tokens=50,
            temperature=0.1,
        )
        text = response.choices[0].message.content
        print(f"OK  {m}: {text[:200]}")
    except Exception as e:
        print(f"ERR {m}: {str(e)[:200]}")
