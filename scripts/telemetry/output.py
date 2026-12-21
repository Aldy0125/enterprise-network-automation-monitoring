"""Text formats for delivery reports."""
import csv
import io


def summary(stats):
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    fields = ["expected", "unique", "missing", "loss_pct", "late", "duplicates"]
    writer.writerow(["device", *fields, "clock_errors", "episodes"])
    for device, row in sorted(stats.items()):
        writer.writerow([device, *(row[k] for k in fields), len(row.get("clock_errors", [])),
                         len(row.get("excursions", []))])
    return stream.getvalue().rstrip()


def metrics(stats):
    lines = []
    for name, key, help_text in [
        ("loss_ratio", "loss_pct", "Fraction of expected messages missing."),
        ("duplicates", "duplicates", "Repeated messages in the capture."),
        ("late", "late", "Out-of-order arrivals in the capture."),
        ("unique", "unique", "Distinct sequence numbers in the capture."),
    ]:
        metric = "campus_capture_" + name
        lines.extend([f"# HELP {metric} {help_text}", f"# TYPE {metric} gauge"])
        for device, row in sorted(stats.items()):
            value = row[key] if key != "loss_pct" else row["missing"] / row["expected"]
            lines.append(f'{metric}{{device="{device}"}} {value:.10g}')
    return "\n".join(lines)


def timeline(stats):
    lines = ["device,first_sequence,last_sequence,event"]
    for device, row in sorted(stats.items()):
        spans = [(a, b, "missing") for a, b in row["gaps"]]
        spans.extend((e["start"], e["end"], "pm25") for e in row.get("excursions", []))
        spans.extend((e["sequence"], e["sequence"], "clock") for e in row.get("clock_errors", []))
        lines.extend(f"{device},{a},{b},{event}" for a, b, event in sorted(spans))
    return "\n".join(lines)
