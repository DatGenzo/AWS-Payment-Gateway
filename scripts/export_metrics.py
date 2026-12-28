"""Xuất metric CloudWatch của một lượt load test ra file Markdown (dạng chữ) để đưa vào repo.

Lấy đúng các metric ở mục 5 của docs/load-test-plan.md bằng API GetMetricStatistics
(giống lệnh `aws cloudwatch get-metric-statistics`), cộng lịch sử trạng thái 3 Alarm.
Khung thời gian: [bắt đầu - 1 phút, kết thúc + 5 phút], giờ Việt Nam (UTC+7).

Cách chạy (PowerShell, từ thư mục gốc repo, credentials lab đã nằm trong $HOME\\.aws\\credentials):
    py scripts\\export_metrics.py --start "2026-12-28 22:20:05" --end "2026-12-28 22:30:12"
"""

import argparse
from datetime import datetime, timedelta, timezone
from pathlib import Path

REGION = "us-east-1"
VN = timezone(timedelta(hours=7))
STAGE = "ci"
API_NAME = f"payment-gateway-api-{STAGE}"
FUNCTIONS = [f"pg-authorizer-{STAGE}", f"pg-transfer-{STAGE}", f"pg-get-wallet-{STAGE}"]
TABLES = [f"Wallets-{STAGE}", f"Transactions-{STAGE}", f"Idempotency-{STAGE}"]
ALARMS = [f"pg-lambda-errors-{STAGE}", f"pg-transaction-canceled-{STAGE}", f"pg-api-5xx-{STAGE}"]
REPO_ROOT = Path(__file__).resolve().parent.parent


# ------------------------------------------------------------ hàm thuần (unit test được)
def parse_local(text):
    """'2026-12-28 22:20:05' (giờ Việt Nam) -> datetime có múi giờ +7."""
    return datetime.strptime(text, "%Y-%m-%d %H:%M:%S").replace(tzinfo=VN)


def build_window(start, end):
    """Khung lấy metric, làm tròn xuống/lên phút để khớp chu kỳ 60 giây."""
    if end <= start:
        raise ValueError("--end phải sau --start")
    begin = (start - timedelta(minutes=1)).replace(second=0, microsecond=0)
    finish = (end + timedelta(minutes=5)).replace(second=0, microsecond=0) + timedelta(minutes=1)
    period = int((finish - begin).total_seconds())  # bội số của 60
    return begin, finish, period


def fmt_num(value):
    if value is None:
        return "—"
    if abs(value - round(value)) < 1e-9:
        return f"{int(round(value)):,}".replace(",", ".")
    return f"{value:,.1f}".replace(",", "X").replace(".", ",").replace("X", ".")


def total(points, stat):
    """Cộng (Sum) hoặc lấy lớn nhất (Maximum) qua các điểm 60 giây."""
    values = [p[stat] for p in points if stat in p]
    if not values:
        return None
    return sum(values) if stat == "Sum" else max(values)


def by_minute(points, stat):
    """{'22:21': giá trị} theo giờ Việt Nam."""
    return {p["Timestamp"].astimezone(VN).strftime("%H:%M"): p[stat] for p in points if stat in p}


# ------------------------------------------------------------ gọi CloudWatch
class Exporter:
    def __init__(self, cloudwatch, begin, finish, period):
        self.cw = cloudwatch
        self.begin, self.finish, self.period = begin, finish, period

    def points(self, namespace, metric, dims, stat, period=60):
        args = {"Namespace": namespace, "MetricName": metric, "Dimensions": dims,
                "StartTime": self.begin, "EndTime": self.finish, "Period": period}
        if stat.startswith("p"):
            args["ExtendedStatistics"] = [stat]
        else:
            args["Statistics"] = [stat]
        data = self.cw.get_metric_statistics(**args)["Datapoints"]
        rows = []
        for p in data:
            row = {"Timestamp": p["Timestamp"]}
            if stat.startswith("p"):
                row[stat] = p.get("ExtendedStatistics", {}).get(stat)
            else:
                row[stat] = p.get(stat)
            rows.append(row)
        return sorted(rows, key=lambda r: r["Timestamp"])

    def whole(self, namespace, metric, dims, stat):
        """Một giá trị cho cả khung (dùng cho p50/p95, không cộng được từ từng phút)."""
        if stat.startswith("p"):
            pts = self.points(namespace, metric, dims, stat, period=self.period)
            return pts[0][stat] if pts else None
        return total(self.points(namespace, metric, dims, stat), stat)


def lambda_dims(name):
    return [{"Name": "FunctionName", "Value": name}]


def api_dims():
    return [{"Name": "ApiName", "Value": API_NAME}, {"Name": "Stage", "Value": STAGE}]


def table_dims(name):
    return [{"Name": "TableName", "Value": name}]


def collect(ex, cloudwatch_alarms):
    sections = []

    rows = []
    for fn in FUNCTIONS:
        d = lambda_dims(fn)
        rows.append([fn,
                     fmt_num(ex.whole("AWS/Lambda", "Invocations", d, "Sum")),
                     fmt_num(ex.whole("AWS/Lambda", "Errors", d, "Sum")),
                     fmt_num(ex.whole("AWS/Lambda", "Throttles", d, "Sum")),
                     fmt_num(ex.whole("AWS/Lambda", "ConcurrentExecutions", d, "Maximum")),
                     fmt_num(ex.whole("AWS/Lambda", "Duration", d, "p50")),
                     fmt_num(ex.whole("AWS/Lambda", "Duration", d, "p95"))])
    sections.append(("1. Lambda theo hàm",
                     ["Hàm", "Invocations", "Errors", "Throttles", "ConcurrentExecutions (Max)",
                      "Duration p50 (ms)", "Duration p95 (ms)"], rows))

    conc = by_minute(ex.points("AWS/Lambda", "ConcurrentExecutions", [], "Maximum"), "Maximum")
    thr = by_minute(ex.points("AWS/Lambda", "Throttles", [], "Sum"), "Sum")
    inv = by_minute(ex.points("AWS/Lambda", "Invocations", [], "Sum"), "Sum")
    minutes = sorted(set(conc) | set(thr) | set(inv))
    rows = [[m, fmt_num(inv.get(m)), fmt_num(conc.get(m)), fmt_num(thr.get(m))] for m in minutes]
    rows.append(["**cả khung**",
                 fmt_num(sum(inv.values()) if inv else None),
                 fmt_num(max(conc.values()) if conc else None),
                 fmt_num(sum(thr.values()) if thr else None)])
    sections.append(("2. Lambda toàn account theo từng phút (giờ Việt Nam)",
                     ["Phút", "Invocations (Sum)", "ConcurrentExecutions (Max)", "Throttles (Sum)"], rows))

    d = api_dims()
    rows = [[API_NAME,
             fmt_num(ex.whole("AWS/ApiGateway", "Count", d, "Sum")),
             fmt_num(ex.whole("AWS/ApiGateway", "4XXError", d, "Sum")),
             fmt_num(ex.whole("AWS/ApiGateway", "5XXError", d, "Sum")),
             fmt_num(ex.whole("AWS/ApiGateway", "Latency", d, "p50")),
             fmt_num(ex.whole("AWS/ApiGateway", "Latency", d, "p95")),
             fmt_num(ex.whole("AWS/ApiGateway", "IntegrationLatency", d, "p50")),
             fmt_num(ex.whole("AWS/ApiGateway", "IntegrationLatency", d, "p95"))]]
    sections.append(("3. API Gateway (stage `ci`)",
                     ["API", "Count", "4XXError", "5XXError", "Latency p50 (ms)", "Latency p95 (ms)",
                      "IntegrationLatency p50 (ms)", "IntegrationLatency p95 (ms)"], rows))

    rows = []
    for table in TABLES:
        d = table_dims(table)
        rows.append([table,
                     fmt_num(ex.whole("AWS/DynamoDB", "ConsumedWriteCapacityUnits", d, "Sum")),
                     fmt_num(ex.whole("AWS/DynamoDB", "TransactionConflict", d, "Sum")),
                     fmt_num(ex.whole("AWS/DynamoDB", "WriteThrottleEvents", d, "Sum")),
                     fmt_num(ex.whole("AWS/DynamoDB", "ReadThrottleEvents", d, "Sum"))])
    sections.append(("4. DynamoDB",
                     ["Bảng", "ConsumedWriteCapacityUnits", "TransactionConflict", "WriteThrottleEvents",
                      "ReadThrottleEvents"], rows))

    canceled = ex.whole("PaymentGateway", "TransactionCanceled", [], "Sum")
    sections.append(("5. Metric filter `PaymentGateway/TransactionCanceled`",
                     ["Metric", "Sum cả khung"], [["TransactionCanceled", fmt_num(canceled)]]))

    rows = []
    for alarm in ALARMS:
        items = cloudwatch_alarms(alarm)
        if not items:
            rows.append([alarm, "—", "không chuyển trạng thái trong khung"])
        for item in items:
            rows.append([alarm, item["Timestamp"].astimezone(VN).strftime("%H:%M:%S"), item["HistorySummary"]])
    sections.append(("6. Lịch sử trạng thái Alarm", ["Alarm", "Lúc (giờ VN)", "Thay đổi"], rows))
    return sections


def render(meta, sections):
    lines = [
        "# Metric CloudWatch — load test tuần 4",
        "",
        f"- Load test chạy: {meta['start']} → {meta['end']} (giờ Việt Nam, Duy báo từ output script)",
        f"- Khung lấy metric: {meta['begin']} → {meta['finish']} (bắt đầu − 1 phút, kết thúc + 5 phút)",
        f"- Account `{meta['account']}`, region `{REGION}`, stack `payment-gateway-{STAGE}`",
        f"- Xuất lúc {meta['exported']} bằng `scripts/export_metrics.py` (API GetMetricStatistics, chu kỳ 60 giây;"
        " p50/p95 tính một lần cho cả khung)",
        "- `—` = CloudWatch không có điểm dữ liệu (metric không phát sinh trong khung, ví dụ không có throttle)",
        "",
    ]
    for title, header, rows in sections:
        lines += [f"## {title}", "", "| " + " | ".join(header) + " |",
                  "|" + "|".join("---" for _ in header) + "|"]
        lines += ["| " + " | ".join(str(c) for c in row) + " |" for row in rows]
        lines.append("")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Xuất metric CloudWatch của lượt load test")
    parser.add_argument("--start", required=True, help='Giờ bắt đầu, ví dụ "2026-12-28 22:20:05" (giờ VN)')
    parser.add_argument("--end", required=True, help='Giờ kết thúc, ví dụ "2026-12-28 22:30:12" (giờ VN)')
    parser.add_argument("--out", default=str(REPO_ROOT / "tests" / "load" / "metrics-week4.md"))
    args = parser.parse_args()

    start, end = parse_local(args.start), parse_local(args.end)
    begin, finish, period = build_window(start, end)
    if datetime.now(VN) < finish:
        print(f"Cảnh báo: chưa tới {finish:%H:%M} (kết thúc + 5 phút), metric có thể chưa đủ. Nên chờ rồi chạy lại.")

    import boto3

    account = boto3.client("sts", region_name=REGION).get_caller_identity()["Account"]
    cloudwatch = boto3.client("cloudwatch", region_name=REGION)

    def alarm_history(name):
        resp = cloudwatch.describe_alarm_history(AlarmName=name, HistoryItemType="StateUpdate",
                                                 StartDate=begin, EndDate=finish, ScanBy="TimestampAscending")
        return resp["AlarmHistoryItems"]

    sections = collect(Exporter(cloudwatch, begin, finish, period), alarm_history)
    meta = {"start": f"{start:%d/%m/%Y %H:%M:%S}", "end": f"{end:%H:%M:%S}",
            "begin": f"{begin:%H:%M}", "finish": f"{finish:%H:%M}", "account": account,
            "exported": f"{datetime.now(VN):%d/%m/%Y %H:%M:%S}"}
    text = render(meta, sections)
    Path(args.out).write_text(text, encoding="utf-8")
    print(text)
    print(f"Đã ghi {args.out}")


if __name__ == "__main__":
    main()
