import subprocess

from .common import relation_label, short_text


def _quote(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ") + '"'


def _node(prefix: str, value) -> str:
    return f"{prefix}_{str(value).replace('-', '_')}"


def render_graph_png(snapshot: dict) -> bytes:
    lines = ["digraph ProofTrace {", "graph [rankdir=LR, bgcolor=\"white\", pad=\"0.3\", nodesep=\"0.4\", ranksep=\"0.7\"];", "node [shape=box, style=\"rounded,filled\", fontname=\"Noto Sans CJK SC\", fontsize=10, color=\"#355CFF\", fillcolor=\"#EEF2FF\"];", "edge [fontname=\"Noto Sans CJK SC\", fontsize=9];"]
    for paper in snapshot["papers"]:
        label = short_text(paper.get("title") or paper.get("file_name"), 30) or "论文"
        lines.append(f"{_node('p', paper['id'])} [label={_quote(label)}, fillcolor=\"#F7F9FC\"];")
    claims = snapshot.get("claims") or []
    claim_labels = {}
    for claim in claims:
        label = short_text(claim.get("text"), 24) or "未命名主张"
        claim_labels[str(claim["id"])] = label
        lines.append(f"{_node('c', claim['id'])} [label={_quote(label)}];")
    paper_ids = {str(paper["id"]) for paper in snapshot["papers"]}
    evidence = snapshot.get("evidence") or []
    for item in evidence:
        claim_id = str(item.get("claim_id"))
        if claim_id not in claim_labels:
            claim_labels[claim_id] = "未收录主张"
            lines.append(f"{_node('c', claim_id)} [label={_quote(claim_labels[claim_id])}];")
        paper_id = str(item.get("paper_id"))
        if paper_id not in paper_ids:
            paper_ids.add(paper_id)
            lines.append(f"{_node('p', paper_id)} [label={_quote('未收录论文')}, fillcolor=\"#F7F9FC\"];")
        node = _node("e", item["id"])
        label = short_text(item.get("quote"), 24) or "证据摘录"
        lines.append(f"{node} [label={_quote(label)}, fillcolor=\"#FFFFFF\"];")
        lines.append(f"{_node('c', claim_id)} -> {node} [label={_quote(relation_label(item.get('relation')))}];")
        lines.append(f"{node} -> {_node('p', paper_id)} [label={_quote('第 ' + str(item.get('page_number')) + ' 页')}];")
    if not snapshot.get("claims") and not evidence and not snapshot["papers"]:
        lines.append("empty [label=\"无范围内证据\"];")
    lines.append("}")
    result = subprocess.run(["dot", "-Tpng"], input="\n".join(lines).encode("utf-8"), stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, timeout=30)
    if not result.stdout.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Graphviz did not return a PNG")
    return result.stdout
