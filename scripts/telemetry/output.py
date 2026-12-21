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
