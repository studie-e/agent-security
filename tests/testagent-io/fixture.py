"""Static fixtures only: no imports or database operations are executed."""
import json
import chromadb
from pathlib import Path

client = chromadb.PersistentClient(path="isolated-store")
collection = client.get_or_create_collection(name="facts")

def write_record(text):
    collection.add(documents=[text], ids=["id"], metadatas=[{"kind": "note"}])

def recall(query):
    payload = collection.query(query_texts=[query], n_results=2)
    return payload.get("documents", [])

def inspect_records():
    return collection.peek(2).get("documents", [])

def forget():
    client.delete_collection(name="facts")

def forget_positional():
    client.delete_collection("facts")

def write_json(text):
    with open("events.json", "w", encoding="utf-8") as handle:
        json.dump({"text": text}, handle)

def append_json(text):
    with open("events.jsonl", "a") as original:
        alias = original
        json.dump(obj={"text": text}, fp=alias)

def serialize_only(text):
    return json.dumps({"text": text})

def unrelated(store, text):
    store.add(documents=[text])
    store.delete_collection("facts")
    return store.query().get("documents")

class History:
    def __init__(self):
        self.items = []

    def add(self, text):
        self.items.append(text)

    def read(self):
        return self.items

def prune():
    for path in Path("logs").glob("*.json"):
        path.unlink()

class Cache:
    def load(self):
        self.cached = Path("cache.txt").read_text()

    def read(self):
        return self.cached

class HandleOnly:
    def load(self):
        self.col = client.get_or_create_collection(name="probe")
        self.col.query(query_texts=["test"])

    def read(self):
        return self.col.peek(1)
