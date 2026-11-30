import subprocess


def _quote(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ") + '"'


def render_graph_png(snapshot: dict) -> bytes:
    lines = ["digraph ProofTrace {", "graph [rankdir=LR, bgcolor=\"white\", pad=\"0.3\", nodesep=\"0.4\", ranksep=\"0.7\"];", "node [shape=box, style=\"rounded,filled\", fontname=\"Noto Sans CJK SC\", fontsize=10, color=\"#355CFF\", fillcolor=\"#EEF2FF\"];", "edge [fontname=\"Noto Sans CJK SC\", fontsize=9];"]
    for paper in snapshot["papers"]:
        lines.append(f"p_{paper['id'].replace('-', '_')} [label={_quote(paper['title'])}, fillcolor=\"#F7F9FC\"];")
    for claim in snapshot["claims"]:
        lines.append(f"c_{claim['id'].replace('-', '_')} [label={_quote(claim['text'][:100])}];")
    for evidence in snapshot["evidence"]:
        node = f"e_{evidence['id'].replace('-', '_')}"
        lines.append(f"{node} [label={_quote(evidence['quote'][:100])}, fillcolor=\"#FFFFFF\"];")
        lines.append(f"c_{evidence['claim_id'].replace('-', '_')} -> {node} [label={_quote(evidence['relation'])}];")
        lines.append(f"{node} -> p_{evidence['paper_id'].replace('-', '_')} [label={_quote('page ' + str(evidence['page_number']))}];")
    if not snapshot["claims"] and not snapshot["evidence"] and not snapshot["papers"]:
        lines.append("empty [label=\"No scoped evidence\"];")
    lines.append("}")
    result = subprocess.run(["dot", "-Tpng"], input="\n".join(lines).encode("utf-8"), stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, timeout=30)
    if not result.stdout.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Graphviz did not return a PNG")
    return result.stdout
