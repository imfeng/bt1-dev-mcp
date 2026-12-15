"""One-screen CLI view, with the same severity policy as SARIF."""
from shlex import quote


def review(hit):
    return (hit.get("confidence") == "low" or hit["id"].startswith(("cli:", "dependency:"))
            or hit["id"] in {"symbol:wallet", "symbol:logging"})


def priority(hit):
    kind = hit["id"].split(":")[0]
    return (hit["id"] != "write:set_weights", hit["id"] == "symbol:logging",
            kind not in ("read", "write"), kind != "write", hit["path"], hit["line"])


def summary(report, path):
    required, optional = [], []
    for hit in report["findings"]:
        (optional if review(hit) else required).append(hit)
    errors = report["errors"]
    if errors or report["truncated"]:
        verdict = "INCOMPLETE"
    elif not report["files"]:
        verdict = "NO SUPPORTED FILES"
    elif required:
        verdict = "MUST FIX"
    elif optional:
        verdict = "REVIEW"
    else:
        verdict = "NO FINDINGS"
    lines = [
        f"bt11-dev-mcp · SDK {report['sdk_version']} · {verdict}",
        f"Files {report['files']}  |  Must fix {len(required)}  |  Review {len(optional)}  |  Errors {len(errors)}",
    ]
    for title, hits in (("Must fix", required), ("Review", optional)):
        if hits:
            hits.sort(key=priority)
            lines.extend(["", title])
            for hit in hits[:5]:
                target = hit["operation"] or hit["guidance"]
                hint = " (name inferred)" if hit.get("confidence") == "low" else ""
                lines.append(f"  {hit['path']}:{hit['line']}  {hit['id']} → {target}{hint}")
            if len(hits) > 5:
                lines.append(f"  … {len(hits) - 5} more in --format json")
    for error in errors[:3]:
        lines.append(f"  {error['path']}  {error['error']}")
    if report["truncated"]:
        lines.append("Scan limits reached. Scan a smaller directory.")
    if errors or report["truncated"]:
        next_step = "Correct scan errors or narrow the path, then rerun."
    elif required or optional:
        next_step = "bt11 rule " + quote((required or optional)[0]["id"])
    elif not report["files"]:
        next_step = "bt11 scan --help"
    else:
        next_step = "bt11 scan --check -- " + quote(path)
    return "\n".join([*lines, "", "Next  " + next_step])
