"""Export migration findings for editors and code scanning."""
from urllib.parse import quote

from .catalog import MIGRATION
from .summary import review


def export_sarif(report: dict, prefix: str = "") -> dict:
    rules = {}
    results = []
    for hit in report["findings"]:
        rule_id = hit["id"]
        rule = rules.setdefault(rule_id, {
            "id": rule_id,
            "name": hit["legacy"],
            "shortDescription": {"text": f"Migrate {hit['legacy']}"},
            "help": {"text": hit["guidance"]},
            "helpUri": hit["source"],
        })
        relative = prefix + hit["path"]
        results.append({
            "ruleId": rule["id"],
            "level": "warning" if review(hit) else "error",
            "message": {"text": hit["guidance"]},
            "locations": [{"physicalLocation": {
                "artifactLocation": {"uri": quote(relative, safe="/")},
                "region": {"startLine": hit["line"]},
            }}],
        })
    notifications = [
        {"level": "error", "message": {"text": f"{item['path']}: {item['error']}"}}
        for item in report["errors"]
    ]
    if report["truncated"]:
        notifications.append({"level": "error", "message": {"text": "Scan limits reached."}})
    return {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [{
            "tool": {"driver": {
                "name": "bt11-dev-mcp",
                "informationUri": MIGRATION,
                "rules": list(rules.values()),
            }},
            "invocations": [{"executionSuccessful": not notifications,
                             "toolExecutionNotifications": notifications}],
            "results": results,
        }],
    }
