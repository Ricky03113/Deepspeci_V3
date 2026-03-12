import os
from dotenv import load_dotenv
from huggingface_hub import InferenceClient

load_dotenv()
token = os.getenv("HF_API_TOKEN")

models = [
    "Qwen/Qwen2.5-7B-Instruct",
    "deepseek-ai/DeepSeek-R1-Distill-Qwen-7B",
    "meta-llama/Llama-3.2-3B-Instruct",
    "HuggingFaceH4/zephyr-7b-beta",
    "mistralai/Mistral-7B-Instruct-v0.3",
    "google/flan-t5-xxl",
    "microsoft/Phi-3.5-mini-instruct",
]

for m in models:
    try:
        client = InferenceClient(model=m, token=token)
        response = client.chat_completion(
            messages=[{"role": "user", "content": "Return only a JSON object: {\"status\": \"ok\"}"}],
            max_tokens=20,
            temperature=0.1,
        )
        text = response.choices[0].message.content
        print(f"OK  {m}: {text[:100]}")
    except Exception as e:
        err_msg = str(e).split('\n')[0]
        print(f"ERR {m}: {err_msg[:100]}")
