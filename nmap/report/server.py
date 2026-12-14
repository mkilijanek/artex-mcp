from runtime import serve, xml_report


def analyze(operation, data):
    root = xml_report(data, "nmaprun")
    counts = root.find("runstats/hosts")
    if operation == "nmap_summary":
        if counts is None:
            raise ValueError("Missing summary")
        return [{field: int(counts.attrib[field]) for field in ("up", "down", "total")}]
    states = {}
    for state in root.iter("state"):
        label = state.get("state", "unknown")[:32]
        states[label] = states.get(label, 0) + 1
    return [{"state": key, "count": value} for key, value in sorted(states.items())]


serve("nmap-report", {
    "nmap_summary": "Return host totals from an existing Nmap XML report.",
    "nmap_state_counts": "Count explicitly reported port states, excluding extraports."
}, analyze)
