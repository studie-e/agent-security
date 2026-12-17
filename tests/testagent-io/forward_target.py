from openai import OpenAI
client = OpenAI()

def complete(owner, text):
    return client.chat.completions.create(
        model="fixture", messages=[{"role": "user", "content": text}])
