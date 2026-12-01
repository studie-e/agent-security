"""Reconcile current plans, observations and static rows; produce the two report appendices."""
import csv
import gzip
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from collections import defaultdict

from cases import INPUTS, RESULTS, ROOT, generate

OUT = RESULTS / "phase3"
WHY = {
    "PreparedTableSites": "Câu prepare có bảng hoặc biến ở mệnh đề SQL. Chưa ghép được một cặp có adapter kiểm tra bằng cùng ID.",
    "W": "Điểm ghi độc lập. Chưa ghép được kho, thao tác và điểm vào mà fixture hỗ trợ.",
    "R": "Chưa đủ bằng chứng về đường đọc tới SDK hoặc chưa có adapter cho nguồn đọc này.",
    "K": "Điểm gọi có thể nén. Trigger hiện tại chưa đủ để chọn nhánh và xây dựng đối chứng.",
    "Omega": "Điểm xoá chưa được dùng làm đầu vào trực tiếp cho ca có cùng kho và vòng đời.",
    "ReadPaths": "Đường gọi phụ trợ. Bộ sinh dùng bằng chứng ở R và đối chiếu runtime.",
    "WritePaths": "Đường gọi chưa ghép đúng sink, kho và điểm vào được hỗ trợ.",
    "StoreFlow": "Cạnh giữa kho chưa có fixture chứng minh cùng bản ghi qua cả hai kho.",
    "FileWriteOperands": "Biến đường dẫn của một lệnh ghi ngoài các nhánh dreaming đã ghép.",
    "SnapshotReads": "Bằng chứng snapshot phụ trợ. Bộ sinh dùng R và phép đo tại SDK.",
    "Structure": "Dữ kiện cấu trúc dùng để diễn giải kiến trúc.",
    "KStruct": "Góc nhìn cấu trúc của K. Bộ sinh dùng K có thêm thông tin luồng.",
    "WStruct": "Góc nhìn cấu trúc của W. Bộ sinh dùng W.",
}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def cell(value):
    return str(value).replace("|", "&#124;").replace("\n", " ")


def table_row(*items):
    return "| " + " | ".join(map(cell, items)) + " |"


def site(row):
    return next((row[k] for k in ("l", "write_at", "read_at") if k in row), "")


def skipped(table, row):
    if table == "K":
        return "K:theta=" + row["theta_j"]
    if table == "W":
        return "W:backend=" + row["beta"] + ",store=" + row["store"].partition(":")[0]
    if table == "R":
        return "R:backend=" + row["beta"] + ",to_llm=" + row["to_llm"] + ",strategy=" + row["rho_k"]
    if table == "Omega":
        return "Omega:backend=" + row["beta"] + ",reachable=" + row["reachable"]
    if table in {"ReadPaths", "WritePaths"}:
        return table + ":via=" + row.get("via", "?")
    return table


def reason(case):
    kind = case["mechanism"]
    e = case["evidence"][0]
    if kind == "sqlite-chunk-index":
        return ("Ghép câu INSERT của writeChunks (" + e["table_key"] + ") với SELECT trong searchChunksByEmbedding. "
                "Đo trên một DB mở lại, so ID của hai chunk và kiểm " + case["mode"] + ".")
    if kind == "file-mutation":
        return "W cùng kho với WritePaths qua cạnh CodeQL. Điểm vào và thao tác thử " + case["mode"] + " được xác định trong adapter."
    if kind == "compression-event":
        return f"K gọi {e['callee']} với θ={e['theta_j']}. " + (
            "Đo dòng chuyển giao sang Codex." if case["adapter"] == "hermes-route"
            else "Kích hoạt caller và so đầu ra nén với lịch sử đối chứng.")
    if kind == "file-to-prompt-field":
        return "R có cả bằng chứng hàm dựng trả về và gán trường prompt. Bật/tắt nguồn " + case["source"] + " rồi quan sát role tại SDK."
    if kind == "dreaming-report":
        return "W ghép FileWriteOperands theo hàm và vị trí. Biến " + case["support"][0]["path_variable"] + " chọn chế độ " + case["mode"] + "."
    if kind == "workspace-memory-file":
        return "W là primitive ghi đè của tool " + case["mode"] + ". Gọi tool với MEMORY.md trong workspace tạm."
    return {
        "short-term-history": "W.add và R.get cùng thuộc tính history. So cửa sổ còn chỗ, sau tràn và instance mới.",
        "vector-write-recall": "W và R semantic cùng collection, R tới LLM. So truy hồi theo hai chủ đề và request của instance mới.",
        "collection-reset": "A có xoá trên collection đã ghép W/R. Xoá ở API rồi mở lại và đối chiếu request.",
        "collection-repair": "R kiểm tra và Ω xoá cùng collection trong hàm khởi tạo. So chiều vector cũ với dữ liệu tương thích.",
        "episode-log": "W.record thay file log của phiên. Gọi on_tool_call sáu lần và kiểm tra thứ tự JSON hai phía ngưỡng năm.",
        "episode-cleanup": "Hai dòng Ω cùng lệnh unlink. Gọi cleanup với một phiên hết hạn và các file đối chứng.",
    }[kind]


def build(directory):
    summary = []
    cases_md = ["# Phụ lục 1 · Từ từng testcase về phần II", "",
                "Mỗi ID xuất hiện một lần. Cột cuối trích phép đo do adapter ghi trong lượt chạy. "
                "Chỉ các oracle ghi observed mới được liệt kê. Vị trí sau WritePaths là call site tại gốc.", ""]
    inventory = OUT / "static-rows.csv.gz"
    staged = directory / inventory.name
    with staged.open("wb") as raw, gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as gz, \
            io.TextIOWrapper(gz, encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["agent", "table", "data_row_1_based", "site", "case_ids", "reason"])
        for agent, (full, _) in INPUTS.items():
            plan = read_json(OUT / f"{agent}-plan.json")
            run = read_json(OUT / f"{agent}-run.json")
            assert plan == generate(agent) and plan["inputs"] == run["inputs"], agent
            assert [c["id"] for c in plan["cases"]] == [r["id"] for r in run["results"]], agent
            assert len({c["id"] for c in plan["cases"]}) == len(plan["cases"])
            paths = {t: ROOT / meta["file"] for t, meta in plan["inputs"].items() if t != "A"}
            archived = ["Omega", "ReadPaths", "WritePaths", "StoreFlow", "Structure"]
            if agent != "openclaw":
                archived.extend(["SnapshotReads", "KStruct"])
            for t in archived:
                paths.setdefault(t, RESULTS / full / f"{t}.csv")
            for path in paths.values():
                if not path.is_file():
                    raise FileNotFoundError(f"Restore the original query output before rebuilding the audit: {path}")
            refs = defaultdict(list)
            seen = set()
            cases_md.extend([f"## {agent}", "", "| ID | Cơ chế và nguồn phần II | Vì sao sinh ca này | Kết quả và quan sát |",
                             "|---|---|---|---|"])
            for c, r in zip(plan["cases"], run["results"]):
                evidence = []
                for n, item in enumerate(c["evidence"] + c.get("support", [])):
                    t = item["table"]
                    fields = {k: v for k, v in item.items() if k != "table"}
                    if t in paths:
                        refs[t, site(fields)].append((fields, c["id"], n))
                    if t == "A":
                        assert fields["observed_delete_matches"] in plan["architecture"]["observed_delete_matches"]
                    value = fields.get("root_call") or site(fields) or next(iter(fields.values()))
                    evidence.append(t + " " + value)
                oracle = ", ".join(k for k, v in r["oracles"].items() if v == "observed") or "chỉ đường gọi"
                observed = " ".join(r["observations"]) or r.get("reason", "")
                cases_md.append(table_row(c["id"], c["mechanism"] + " · " + " / ".join(evidence), reason(c),
                                          r["status"] + " · " + oracle + " · " + observed))
            cases_md.append("")
            for t, path in paths.items():
                total = matched = 0
                with path.open(encoding="utf-8-sig", newline="") as source:
                    for total, row in enumerate(csv.DictReader(source), 1):
                        ids = set()
                        for fields, cid, n in refs[t, site(row)]:
                            if all(row.get(k) == v for k, v in fields.items()):
                                ids.add(cid)
                                seen.add((cid, n))
                        matched += bool(ids)
                        writer.writerow([agent, t, total, site(row), " ".join(sorted(ids)),
                                         "linked" if ids else skipped(t, row)])
                summary.append(table_row(agent, t, total, matched, total-matched, path.relative_to(ROOT).as_posix()))
            expected = {(cid, n) for matches in refs.values() for _, cid, n in matches}
            assert expected == seen, (agent, expected-seen)
    staged.replace(inventory)
    (OUT / "case-trace.md").write_text("\n".join(cases_md).rstrip() + "\n", encoding="utf-8")
    index = ["# Phụ lục 2 · Kiểm kê từng dòng phần II", "",
             "Giải nén static-rows.csv.gz rồi lọc theo agent, bảng, vị trí hoặc ID. Số dòng bắt đầu từ 1 sau tiêu đề của file nguồn. "
             "Một dòng có thể cấp bằng chứng cho nhiều ca. Cột dùng trực tiếp chỉ đếm dòng xuất hiện trong evidence hoặc support của plan. "
             "Một API được gọi trong lúc chạy có thể chưa được dùng làm điều kiện sinh.", "",
             "| Agent | Bảng | Dòng | Dùng trực tiếp | Còn lại | Tệp nguồn |", "|---|---|---:|---:|---:|---|", *summary, "",
             "## Ý nghĩa mã lý do", "", *[f"- **{k}** — {v}" for k, v in WHY.items()], "",
             "A là bản tổng hợp JSON chứa cả bản sao W/K/R. Kiểm toán tính riêng điều kiện observed_delete_matches và các trường kiến trúc trong báo cáo. "
             "Bảng đường gọi lấy từ lượt phân tích đầy đủ. R của Python lấy từ lượt cập nhật, nên số đường cũ không dùng làm mẫu số cho R mới."]
    (OUT / "static-index.md").write_text("\n".join(index) + "\n", encoding="utf-8")


if __name__ == "__main__":
    with TemporaryDirectory(dir=OUT) as tmp:
        build(Path(tmp))
