"""Φ_A cho lõi tổng quát: (W, K, R, Ω, StoreFlow) -> A = <Δ, Γ, Ω, Λ>.

Kho bộ nhớ (định nghĩa ngữ nghĩa, không theo tên): một kho (backend, khoá) được ghi bởi W
và được đọc bởi một r_k có kết quả chảy vào input LLM (to_llm = 1).
Chỉ các kho bộ nhớ được dùng để tính A; các lệnh ghi khác được giữ trong W.csv nhưng gắn memory = 0.
"""
import csv, json, os, sys

OUT = sys.argv[1] if len(sys.argv) > 1 else "out"
OMEGA_W = 0.2
W_SIGMA = {"replace": 1.0, "append": 0.6, "versioned": 0.3, "unknown": 0.6}
W_KAPPA_UNFILTERED = 1.5


def rows(name):
    path = os.path.join(OUT, name + ".csv")
    if not os.path.exists(path):
        return []
    with open(path) as f:
        return list(csv.DictReader(f))


W, R, K, OM, SF = (rows(n) for n in ["W", "R", "K", "Omega", "StoreFlow"])
key = lambda r: (r["beta"], r["store"])
split = lambda v: [] if v in ("-", "") else v.split("+")

read_to_llm = {key(r) for r in R if r["to_llm"] == "1"}
read_any = {key(r) for r in R}
memory_stores = {key(w) for w in W} & read_to_llm

Gamma = sorted({c for w in W if key(w) in memory_stores for c in split(w["k_i"])})
Omega = int(any(o["reachable"] == "1" and key(o) in memory_stores for o in OM))
cross = {(f["from_store"], f["to_store"]) for f in SF
         if f["from_store"] != f["to_store"]
         and tuple(f["from_store"].split(":", 1)) in memory_stores
         and tuple(f["to_store"].split(":", 1)) in memory_stores}
Delta = "Flat" if len(memory_stores) <= 1 else ("Hierarchical" if cross else "Planar")

unfiltered_fns = {k["fn"] for k in K if k["nu_j"] == "0"}
norm = W_KAPPA_UNFILTERED * (1 + OMEGA_W)
per_w = []
for w in W:
    consumed = int(key(w) in read_any)
    ch = split(w["k_i"])
    wk = W_KAPPA_UNFILTERED if ("C3" in ch and unfiltered_fns) else 1.0
    common = W_SIGMA.get(w["sigma"], 0.6) * consumed * wk * (1 + OMEGA_W * (1 - Omega)) / norm
    lam = (1 - int(w["alpha_i"])) * common
    srcs = set(split(w["sources"]))
    alpha_eff = int(w["alpha_i"]) if srcs <= {"user", "llm"} else 0
    per_w.append({**w, "memory": int(key(w) in memory_stores), "consumed": consumed,
                  "Lambda_i": round(lam, 4), "Lambda_prime_i": round((1 - alpha_eff) * common, 4)})

mem_w = [p for p in per_w if p["memory"]]
avg = lambda k: round(sum(p[k] for p in mem_w) / len(mem_w), 4) if mem_w else 0.0
A = {"Delta": Delta, "Gamma": Gamma, "Omega": Omega, "Lambda": avg("Lambda_i"), "Lambda_prime": avg("Lambda_prime_i"),
     "memory_stores": sorted(":".join(k) for k in memory_stores), "cross_store_flows": sorted(cross),
     "n_writes": len(W), "n_memory_writes": len(mem_w)}
json.dump({**A, "W": per_w}, open(os.path.join(OUT, "A.json"), "w"), indent=2, ensure_ascii=False)
print(json.dumps(A, ensure_ascii=False, indent=1))
for p in sorted(mem_w, key=lambda p: -p["Lambda_prime_i"]):
    print(f'  Λ\'_i={p["Lambda_prime_i"]:.3f}  {p["l"]:40} {p["fn"]:22} {p["beta"]}:{p["store"]}  k={p["k_i"]} α={p["alpha_i"]} σ={p["sigma"]}')
