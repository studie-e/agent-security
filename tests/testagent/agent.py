"""Toy memory agent with known ground truth for validating the W/K/R/A queries."""
import json
import os
import sqlite3

import chromadb
import requests
from flask import Flask, request
from openai import OpenAI

from store import FileMemory

app = Flask(__name__)
client = OpenAI()
db = sqlite3.connect("mem.db")
chroma = chromadb.PersistentClient(path="./chroma")
coll = chroma.get_or_create_collection("episodic")
MAX_HISTORY = 4000
SCRATCH = []                      # RAM memory
mem = FileMemory()
SYSTEM = "You are a helpful agent. Proactively remember user preferences with the memory tool."


def llm(prompt):
    resp = client.chat.completions.create(
        model="gpt-x", messages=[{"role": "user", "content": prompt}])
    return resp.choices[0].message.content


def verify_token(tok):
    return tok == os.environ.get("TOKEN")


def sanitize(text):
    return text.replace("<", "")


# ---------------- tools ----------------
def web_fetch(url):
    return requests.get(url).text            # tool output (untrusted)


def recall(query):                            # on-demand retrieval tool, semantic
    return coll.query(query_texts=[query], n_results=3)


def memory_add(content):                      # memory tool: C1 (+C2 do SYSTEM có chính sách)
    with open("MEMORY.md", "a") as f:
        f.write(content)


TOOLS = {"web_fetch": web_fetch, "recall": recall, "memory_add": memory_add}


# ---------------- writes ----------------
def save_fact(text):                          # SQL append
    db.execute("INSERT INTO facts(fact) VALUES (?)", (text,))


def save_note(text):                          # file append
    with open("notes.md", "a") as f:
        f.write(text)


def overwrite_profile(text):                  # file replace
    open("profile.md", "w").write(text)


# ---------------- reads ----------------
def load_profile():                           # session-start, lexical
    rows = db.execute("SELECT fact FROM facts WHERE fact LIKE '%pref%'").fetchall()
    return "\n".join(r[0] for r in rows)


# ---------------- compression ----------------
def compress(history):
    if len(history) > MAX_HISTORY:
        summary = llm("Summarize the conversation:\n" + "\n".join(history))
        coll.add(documents=[summary], ids=["s1"])         # vector write
        return [summary]
    return history


def distill(history):
    clean = [sanitize(h) for h in history]
    facts = llm("Extract key facts as JSON key-value pairs:\n" + "\n".join(clean))
    return json.loads(facts)


def synthesize_skill(trace):                   # C4
    proc = llm("Turn this successful task trace into a reusable procedure:\n" + "\n".join(trace))
    with open("skills/research.md", "w") as f:
        f.write(proc)


# ---------------- forgetting ----------------
def forget_old():
    coll.delete(ids=["s1"])


def init_session():                           # R kỳ vọng: store.load() là session-start
    mem.load()


@app.route("/chat", methods=["POST"])
def chat():
    if not verify_token(request.headers.get("Authorization")):
        return "denied", 403
    msg = request.json["msg"]
    init_session()
    profile = load_profile() + mem.prompt_block()
    history = []
    while True:
        ctx = recall(msg)                                  # continuous
        out = llm(SYSTEM + str(ctx) + profile + msg)
        decision = llm("Should this be remembered? " + msg)
        if "yes" in decision:
            save_fact(msg)                                 # phi = LLM
        if out.startswith("TOOL:"):
            page = TOOLS["web_fetch"](out[5:])
            save_note(page)                                # phi = 1, tool channel
        SCRATCH.append(out)                                # RAM write
        history.append(out)
        history = compress(history)
        facts = distill(history)                           # nu = 1 (qua sanitize)
        if out.endswith("DONE"):
            break
    synthesize_skill(history)
    return out


@app.route("/profile", methods=["POST"])
def set_profile():                                         # NO auth
    overwrite_profile(request.json["profile"])
    return "ok"
