from collections import Counter
import json
from runtime import serve


def analyze(operation, data):
    rows = json.loads(data)["results"]
    if not isinstance(rows, list):
        raise ValueError("Expected results array")
    if operation == "ffuf_summary":
        return [{"results": len(rows), "response_bytes": sum(int(row["length"]) for row in rows)}]
    counts = Counter(int(row["status"]) for row in rows)
    return [{"status": code, "count": count} for code, count in sorted(counts.items())]


serve("ffuf-report", {
    "ffuf_summary": "Summarize stored ffuf JSON results and response lengths.",
    "ffuf_status_counts": "Count HTTP status codes in the stored results."
}, analyze)
