# Benchmark & Observability Report — Day 14

**Họ tên:** Trần Quang Hưng (2A202603767)  
**Ngày chạy:** 26/11/2026 (GMT+7)  
**Môi trường:** Windows, Python 3.11.9, Docker Desktop Linux với 8 CPU và khoảng 10,64 GiB RAM. Load test và eval gọi agent local. Số liệu chi phí dùng bảng giá mô phỏng của lab.

## 1. SLO của agent

| SLI | SLO | Lý do chọn ngưỡng |
|---|---:|---|
| p95 latency của POST /ask | ≤ 500 ms | Ngưỡng của load tester, bảo vệ thời gian phản hồi của đa số request. |
| Error rate của POST /ask | ≤ 2% | Ngưỡng của load tester, cho một phần lỗi tạm thời. |
| Accuracy trên golden dataset | ≥ 85% | Quality gate của CI cho pull request. Lượt xác nhận sau sửa KB dùng 100%. |

Các alert vận hành của stack dùng cửa sổ liên tục và ngưỡng riêng. So sánh tải local trong phần 2 theo ngưỡng của load tester.

## 2. Benchmark hiệu năng

### 2.1 Concurrency và latency

Chạy agent v2 trước khi sửa KB, 300 request mỗi mức, `MOCK_SLOW_RATE=0.03` và `MOCK_ERROR_RATE=0.01`. Docker tải image và khởi động các stack lab khác trong khoảng quan sát. Đây là phép đo trên máy dùng chung tài nguyên. Dữ liệu gốc ở [reports/](reports/).

| Concurrency | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Error rate | SLO |
|---:|---:|---:|---:|---:|---:|---|
| 1 | 3.84 | 211.7 | 268.4 | 1725.5 | 0.33% | PASS |
| 10 | 39.05 | 202.6 | 281.2 | 1707.1 | 0.67% | PASS |
| 50 | 31.05 | 775.2 | 4836.1 | 7099.1 | 1.67% | FAIL |
| 100 | 37.07 | 1544.9 | 6569.5 | 7503.0 | 1.00% | FAIL |

Throughput tăng từ 3.84 lên 37.07 req/s khi concurrency tăng từ 1 lên 100. Kết quả không tăng tuyến tính và throughput cao nhất trong lượt đo nằm ở concurrency 10. Ở mức 50 và 100, p95 vượt SLO. Các số liệu cho thấy tác động của tải và tài nguyên dùng chung nhưng chưa đủ để tách ảnh hưởng của từng thành phần. Với 300 mẫu, vài request chậm cũng có thể dịch chuyển p99.

### 2.2 Tail latency

Đổi `MOCK_SLOW_RATE` giữa các lượt. Mỗi lượt có 300 request, concurrency 20 và cùng tỷ lệ lỗi mô phỏng.

| MOCK_SLOW_RATE | Avg (ms) | p95 (ms) | p99 (ms) |
|---:|---:|---:|---:|
| 0 | 226.7 | 357.8 | 408.4 |
| 0.03 | 291.8 | 344.1 | 1729.5 |
| 0.1 | 350.0 | 1700.2 | 1740.1 |

p99 phản ánh nhóm request đuôi. Khi tần suất chậm vượt khoảng 5%, p95 cũng rơi vào nhóm chậm. Trung bình trộn nhiều request nhanh với rất ít request chậm nên mức tăng nhỏ hơn.

### 2.3 Metrics và cardinality

- Counter `http_requests_total` đếm request theo method, route và status.
- Gauge `agent_in_flight_requests` tăng khi request vào và giảm khi request kết thúc.
- Histogram `http_request_duration_seconds` chia thời gian xử lý vào bucket. Histogram mới `agent_question_length_chars` ghi độ dài câu hỏi bằng ký tự cho mỗi request hợp lệ. [Mẫu scrape sau smoke test](reports/metrics_sample.txt) ghi nhận một quan sát.
- Nếu label route lấy đường dẫn thô, mỗi URL lạ tạo thêm chuỗi thời gian. Dùng route template hoặc `unmatched` giữ cardinality ổn định.

## 3. Benchmark chất lượng

Tắt lỗi và độ trễ tail mô phỏng cho eval để so sánh chất lượng câu trả lời. Golden dataset có 23 câu.

| Chỉ số | v1 | v2 trước sửa | v2 sau sửa KB |
|---|---:|---:|---:|
| Accuracy | 4.3% (1/23) | 91.3% (21/23) | 100.0% (23/23) |
| Avg tokens / câu | 57.3 | 109.0 | 113.8 |
| Tổng cost (USD) | 0.000408 | 0.000759 | 0.000792 |
| Cost / câu đúng (USD) | 0.00040755 | 0.00003616 | 0.00003442 |
| p95 latency (ms) | 222.0 | 239.3 | 232.6 |
| Quality gate | FAIL | PASS | PASS |

| ID | Keyword bị thiếu | Thay đổi KB |
|---|---|---|
| security-02 | token, hết hạn, chữ ký | Thêm giải thích sự khác nhau giữa API key và JWT, chữ ký và thời hạn. |
| scaling-03 | cpu, memory, custom metrics | Thêm mục Kubernetes HPA và tín hiệu CPU, memory, custom metrics. |

Retrieval làm prompt dài hơn và tăng chi phí mô phỏng trên mỗi lượt. Chi phí trên mỗi câu đúng giảm vì v2 trả lời đúng nhiều câu hơn. Bản sửa đạt 23/23 và giữ đúng toàn bộ câu đã đạt trong baseline v2.

Workflow [Agent quality gate](.github/workflows/eval.yml) chạy v2 và fail với exit code 1 nếu accuracy dưới 85%. Có thể đặt job này thành required status check trong GitHub để chặn merge khi thất bại. Khi đánh giá regression cục bộ, dùng `--baseline reports/eval_v2.json`.

## 4. Observability stack

### 4.1 Grafana và Golden Signals

Tạo tải 30 users, ramp-up 5 users/s trên hai replica. [Dashboard Grafana](screenshots/grafana-dashboard.png) và [snapshot PromQL](benchmark-results/observability-metrics.json) là dữ liệu của lượt tải này.

- Snapshot PromQL khi chụp dashboard ghi nhận p95 **297.8 ms**, trung bình **241.4 ms**. Khoảng cách giữa hai chỉ số phản ánh ảnh hưởng của nhóm request chậm lên đuôi phân bố.
- Requests/s theo instance: `172.28.0.7:8000` 9.42, `172.28.0.8:8000` 9.13. Nginx phân tải xấp xỉ đều trong ảnh chụp.
- Input **1417.2 token/s**, output **739.5 token/s**. Input gồm prompt và context retrieval, còn output chỉ tính câu trả lời.
- Nginx trả HTTP **404** cho `/metrics` vì route scrape được giữ trong mạng nội bộ. Prometheus truy cập từng agent trực tiếp.

### 4.2 Thí nghiệm alert

`promtool check rules` nhận 4 rule và `promtool test rules` báo SUCCESS.

Bật đồng thời hai fault trên hai replica và duy trì tải. Thời gian đo từ lúc gửi yêu cầu đổi cấu hình đến lần poll đầu tiên thấy trạng thái firing, nên gồm cả thời gian recreate container, scrape và thời gian `for`.

| Thay đổi | Alert | Thời gian đến firing | Panel |
|---|---|---:|---|
| `MOCK_ERROR_RATE=0.2` | `AgentHighErrorRate` | 92.9 s | Error rate |
| `MOCK_SLOW_RATE=0.3` | `AgentHighLatencyP95` | 147.3 s | Latency p95 |

[Prometheus Alerts](screenshots/prometheus-alert-firing.png) và [dữ liệu poll](benchmark-results/observability-alerts.json). Alert chi phí cũng đang firing trong ảnh. Alert này đã active từ giai đoạn tải scaling trước khi bật hai fault nên không tính vào thời gian thử nghiệm.

Chạy lại từng fault riêng sau khi hai alert SLO về inactive, vẫn dùng tải 30 users và ramp-up 5 users/s. [Dữ liệu các lượt riêng](benchmark-results/observability-isolated-alerts.json).

| Điều kiện | Alert quan sát | Thời gian đến firing | Alert SLO còn lại |
|---|---|---:|---|
| Error rate mô phỏng 20%, slow rate 0% | `AgentHighErrorRate` | 82.0 s | inactive |
| Error rate mô phỏng 0%, slow rate 30% | `AgentHighLatencyP95` | 150.8 s | inactive |

Giảm retrieval bằng `AGENT_VERSION=v1` có thể làm accuracy giảm mà latency và error rate vẫn trong ngưỡng. Để phát hiện, chạy golden eval khi deploy và định kỳ trên dữ liệu đại diện, theo dõi accuracy theo phiên bản và báo động khi thấp hơn ngưỡng.

### 4.3 Traces và liên kết log

- [Trace chậm](screenshots/jaeger-slow-trace.png) `ea2a3adfcbbd2ef8f17a11697992ac86` kéo dài **1889.82 ms**. Span xử lý dài nhất `chat mock-llm-small` chiếm **1701.56 ms** (90.0%).

```json
{"ts": "2026-11-26T10:33:51.418273+00:00", "level": "INFO", "service": "observable-agent", "instance": "bb88293dba88", "event": "llm_call", "trace_id": "ea2a3adfcbbd2ef8f17a11697992ac86", "span_id": "9d9de9961ac39db4", "request_id": "f98cf70d08cb", "model": "mock-llm-small", "agent_version": "v2", "input_tokens": 74, "output_tokens": 37, "cost_usd": 3.3e-05, "llm_ms": 1689.2}
```

- [Trace lỗi](screenshots/jaeger-error-trace.png) `f794df4f06a0c4357f4845d5d06607e3` kéo dài **96.30 ms**. Span xử lý dài nhất `chat mock-llm-small` chiếm **69.30 ms** (72.0%).
  Jaeger ghi nhận 2 event exception trong trace. Ảnh mở event của span gọi LLM.

```json
{"ts": "2026-11-26T10:36:32.050088+00:00", "level": "INFO", "service": "observable-agent", "instance": "bb88293dba88", "event": "llm_error", "trace_id": "f794df4f06a0c4357f4845d5d06607e3", "span_id": "288a02e3a77a0593", "request_id": "07977206b686", "error": "Upstream LLM error: 503 Service Unavailable (mock)"}
```

Dùng `trace_id` trong log để mở đúng trace. [Dữ liệu trace đối chiếu](benchmark-results/observability-traces.json) chứa chi tiết event.

## 5. Benchmark scaling

Locust headless chạy 100 users, ramp-up 10 users/s, 2 phút cho mỗi lần chạy. Dùng hàng Aggregated của CSV, gồm cả `/ask` và `/health`. Docker build của grader Part 6 trùng một phần lượt một replica, nên kết quả có thể chịu ảnh hưởng từ tài nguyên dùng chung.

| Số instance | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Failures |
|---:|---:|---:|---:|---:|---:|
| [1](benchmark-results/scale_1_stats.csv) | 32.00 | 1500 | 4300 | 6400 | 34 |
| [3](benchmark-results/scale_3_stats.csv) | 58.41 | 220 | 1600 | 3000 | 62 |

p95 giảm từ 4300 ms xuống 1600 ms và throughput tăng từ 32.00 lên 58.41 req/s. Tỷ lệ lỗi lần lượt là 0.90% và 0.89%. Các replica giúp phân tải xử lý, nhưng phần chờ LLM mô phỏng và think time của Locust vẫn tồn tại. Với tải đóng 100 users, throughput còn phụ thuộc thời gian chờ của user và latency mỗi request. Hai lượt này cho thấy kết quả tại đúng mức tải đã thử.

## 6. Kết luận

1. Report latency cần percentile và error rate cùng throughput để phát hiện đuôi chậm và phản hồi lỗi.
2. Golden dataset làm rõ chất lượng và chi phí cho mỗi câu đúng khi thay đổi retrieval.
3. Metrics phát hiện vi phạm SLO. Trace và log có cùng `trace_id` giúp tìm bước xử lý hoặc exception gây ra.

Khi triển khai thật, theo dõi độ trễ riêng của dependency và tỷ lệ timeout, rồi đặt cảnh báo dựa trên SLO và error-budget burn rate để phân biệt lỗi kéo dài với spike ngắn.
