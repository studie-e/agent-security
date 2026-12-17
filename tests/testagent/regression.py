"""Static-analysis fixtures; these functions are not executed."""
from agent import llm, compress


def count_guard(history, message_count, usage):
    if message_count > 50 or usage > 0.8:
        return compress(history)  # theta contains 50; never time


def capture_guard(history, capture):
    if capture > 429:
        return compress(history)  # never 429


def http_outer(history, resp):
    if resp.status == 429:
        return middle_one(history)


def middle_one(history):
    return middle_two(history)


def middle_two(history):
    return inner(history)


def inner(history):
    return compress(history)  # never 429


class First:
    def compact_context(self, history):
        return llm(str(history))


class Second:
    def compact_context(self, history):
        return llm(str(history))


class Unrelated:
    def transform(self, history):
        return history


def ambiguous(worker, history):
    return worker.compact_context(history)  # two unique-name targets


def manual(history):
    return compress(history, force=True)  # static fixture: theta contains manual


def explicit_event(history):
    return compress(history, trigger="quota_exhausted")


class Cache:
    def load(self):
        from pathlib import Path
        self.cache = list(dict.fromkeys(Path("cache.txt").read_text().splitlines()))

    def prompt(self):
        parts = ["header", *self.cache]
        return llm("\n".join(p.strip() for p in parts if p))

def batch_write(action, items):
    from agent import save_fact
    if action == "add":
        for item in items:
            save_fact(item)

# --- P1: delete_collection với tên từ biến ---
def cleanup_collection():
    import chromadb
    client = chromadb.PersistentClient(path="./chroma")
    collection_name = "agent_memory"
    client.delete_collection(collection_name)


# --- P2: vector write không sinh dòng trùng ---
def write_to_vector(texts, metas):
    import chromadb
    client = chromadb.PersistentClient(path="./chroma")
    col = client.get_or_create_collection("agent_memory")
    col.add(documents=texts, ids=["id1"], metadatas=metas)


# --- P4: json.load từ file handle ---
def load_memory_json():
    import json
    with open("episodes.json", "r") as f:
        data = json.load(f)
    return data


# --- P5: Path.unlink() xóa file ---
def delete_log():
    from pathlib import Path
    log_file = Path("log.json")
    log_file.unlink()
