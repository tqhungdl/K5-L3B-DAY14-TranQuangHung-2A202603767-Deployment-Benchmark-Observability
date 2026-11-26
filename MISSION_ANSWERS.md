# Day 14 Lab - Mission Answers

## Part 1: Localhost vs Production

### Exercise 1.1: Anti-patterns found
1. `OPENAI_API_KEY` và chuỗi kết nối `DATABASE_URL` chứa thông tin xác thực được ghi thẳng trong mã. Nếu dùng giá trị thật, chúng có thể lộ qua lịch sử Git.
2. Handler ghi API key, câu hỏi và câu trả lời ra log bằng `print()`, làm lộ dữ liệu và gây khó khăn khi lọc log.
3. Uvicorn bind vào `localhost` và cố định cổng `8000`, nên không nhận kết nối từ bên ngoài container và không dùng cổng do nền tảng cấp.
4. `DEBUG = True` được khai báo cố định và Uvicorn bật `reload=True` vô điều kiện. Cờ `DEBUG` không điều khiển reload.
5. Ứng dụng chỉ có route `/` chào hỏi, thiếu endpoint riêng để kiểm tra liveness và readiness.
6. Ứng dụng thiếu hook shutdown để dọn tài nguyên khi dừng tiến trình.

### Exercise 1.2: Local run

`POST /ask?question=Hello` trả HTTP 200. Response đã ghi nhận:

```json
{"answer":"Tôi là AI agent được deploy lên cloud. Câu hỏi của bạn đã được nhận."}
```

[develop/app.py, dòng 33–38](01-localhost-vs-production/develop/app.py#L33) ghi key và dữ liệu câu hỏi bằng `print()` trong handler `ask_agent`. [production/app.py, dòng 111–123](01-localhost-vs-production/production/app.py#L111) ghi độ dài câu hỏi và câu trả lời trong handler production.

### Exercise 1.3: Comparison table

Smoke test bản production trả `GET /health → 200` với `"status":"ok"`, và `GET /ready → 200` với `{"ready":true}`.

| Feature | Develop | Production | Why Important? |
|---------|---------|------------|----------------|
| Config | Key, host và cổng ghi trong mã | `config.py` đọc biến môi trường như `HOST`, `PORT` và `DEBUG` | Dùng cùng mã nguồn ở nhiều môi trường và cấp secret từ bên ngoài. |
| Health check | Route `/` trả lời chào, thiếu probe chuyên dụng | `/health` báo liveness, `/ready` trả HTTP 503 khi cờ sẵn sàng chưa bật | Nền tảng có thể kiểm tra tiến trình và load balancer có thể chỉ gửi traffic đến instance sẵn sàng. |
| Logging | `print()` ghi cả key và nội dung request | Dùng `logging`, ghi sự kiện và độ dài câu hỏi/câu trả lời | Dễ lọc theo sự kiện và tránh ghi key hay nội dung hội thoại vào log ứng dụng. |
| Shutdown | Không có hook dọn tài nguyên ở cấp ứng dụng | Uvicorn quản lý graceful shutdown, FastAPI `lifespan` hạ cờ readiness và mô phỏng dọn tài nguyên | Cho request đang xử lý thời gian hoàn tất và tạo điểm để đóng kết nối khi dừng. |

## Part 2: Docker

### Exercise 2.1: Dockerfile questions
1. Base image: `python:3.11`.
2. Working directory: `/app`.
3. Copy `requirements.txt` trước để giữ cache cài dependencies khi chỉ sửa mã nguồn.
4. `ENTRYPOINT` đặt chương trình chính. `CMD` đặt lệnh hoặc tham số mặc định.

### Exercise 2.3: Image size comparison
- Develop: **426 MB**
- Production: **57.4 MB**
- Giảm **86,5%** theo cùng cột CONTENT SIZE của `docker image ls`. Stage builder cài dependency và công cụ build, còn runtime dùng base slim và chỉ nhận dependency cùng code cần chạy.

### Exercise 2.2 và 2.4: Chạy container và Compose

- Container develop trả HTTP 200 cho `POST /ask?question=Hello`, với trường JSON `answer` chứa câu trả lời mock.
- Nginx nhận traffic host cổng 80 và proxy tới agent:8000. Redis:6379 làm cache, Qdrant:6333 phục vụ vector dữ liệu. Các service cùng mạng `internal`; Compose đợi Redis và Qdrant healthy trước khi khởi động agent.
- Sau khi Compose báo các service healthy, `GET /health` và `POST /ask` đều trả `HTTP/1.1 200 OK` với header `Server: nginx`. Response của `/ask` có `{"answer":"Tôi là AI agent được deploy lên cloud. Câu hỏi của bạn đã được nhận."}`.

```text
Client → Nginx :80 → Agent :8000
                     ├─ Redis :6379
                     └─ Qdrant :6333
```

## Part 3: Cloud Deployment

### Exercise 3.1: Railway deployment

URL: [agent Part 6 trên Railway](https://just-optimism-production-a991fe2b.up.railway.app/health). Railway ban đầu chọn Dockerfile Go ở gốc repo và lỗi thiếu `go.mod`. Bản deploy sửa dùng code Python trong `06-lab-complete/` và báo SUCCESS. Sau khi kết nối dịch vụ Redis qua mạng riêng Railway, `/health` và `/ready` đều trả 200. `POST /ask` thiếu API key trả 401 và có key hợp lệ trả 200. Xem [DEPLOYMENT.md](DEPLOYMENT.md).

### Exercise 3.2: Railway và Render

[`railway.toml`](06-lab-complete/railway.toml) khai báo builder Dockerfile và `healthcheckPath` cho Railway. [Blueprint Render mẫu](03-cloud-deployment/render/render.yaml) mô tả dịch vụ trong `services`, dùng `type: web`, runtime, build/start command, `healthCheckPath` và `envVars`. Hai nền tảng đều có thể dùng probe `/health` và cấp biến môi trường trên platform. Railway dùng Dockerfile của Part 6, còn blueprint Render mẫu dùng runtime Python và khai báo trực tiếp lệnh build/start.

### Exercise 3.3: Cloud Run

1. Cloud Build cài dependencies và chạy pytest ở bước test.
2. Bước build gắn hai tag, commit SHA và `latest`, rồi push cả hai lên registry trong cấu hình mẫu.
3. Bước deploy đưa tag commit SHA lên Cloud Run ở `asia-southeast1` và tham chiếu secret từ Secret Manager.
4. `service.yaml` minh hoạ cấu hình replica 1–10, concurrency 80, timeout 60s, startup probe `/ready` và liveness probe `/health`.

## Part 4: API Security

### Exercise 4.1-4.3: Test results
Trích từ `curl -i`. API key và JWT được loại khỏi phần ghi lại request.

```text
Develop, thiếu X-API-Key:
HTTP/1.1 401 Unauthorized
{"detail":"Missing API key. Include header: X-API-Key: <your-key>"}

Develop, key hợp lệ:
HTTP/1.1 200 OK
{"question":"Hello","answer":"Tôi là AI agent được deploy lên cloud. Câu hỏi của bạn đã được nhận."}

Production, JWT lấy từ POST /auth/token, request thứ 11:
HTTP/1.1 429 Too Many Requests
x-ratelimit-limit: 10
x-ratelimit-remaining: 0
retry-after: 58
{"detail":{"error":"Rate limit exceeded","limit":10,"window_seconds":60,"retry_after_seconds":58}}
```

Request production đầu tiên với JWT trả 200, còn 9 request trong cửa sổ.

### Exercise 4.4: Cost guard implementation
Cost guard kiểm tra ngân sách tổng và ngân sách theo user trước khi gọi LLM. Sau khi trả lời, hệ thống ước tính input/output token, áp đơn giá theo từng loại và cộng chi phí đã phát sinh. Ví dụ Part 4 trả 402 khi user hết ngân sách và 503 khi dịch vụ hết ngân sách tổng. Rate limit giới hạn số request trên đơn vị thời gian, trong khi cost guard giới hạn tổng chi phí. Bản Part 6 dùng Redis để chia sẻ tổng chi phí theo ngày UTC qua mọi worker.

## Part 5: Scaling & Reliability

### Exercise 5.1-5.5: Implementation notes
`/health` kiểm tra tiến trình còn sống, còn `/ready` kiểm tra khả năng nhận traffic, gồm kết nối Redis. Shutdown qua SIGTERM cho phép server hoàn tất request đang chạy và đóng tài nguyên trong lifespan. Redis chia sẻ hội thoại qua các replica, nên Nginx có thể chuyển request sang worker khác trong cùng một session.

Chạy Compose với ba replica rồi chạy `test_stateless.py` qua Nginx. Dùng cổng host 8081 để tránh stack observability đang giữ 8080. Script gửi 5 câu cùng session, sau đó đọc lại 10 mục user/assistant. Kết quả cuối:

```text
Request 1: [instance-2b662c]
Request 2: [instance-d23d7c]
Request 3: [instance-3e4b6c]
Request 4: [instance-2b662c]
Request 5: [instance-d23d7c]
Total requests: 5
Total messages: 10
✅ Session history preserved across all instances via Redis!
```

Phép thử xác nhận dữ liệu chia sẻ giữa các replica trong vòng đời stack. Script không dừng replica giữa các lượt.

## Part 6: Production readiness

Chạy `python check_production_ready.py` đầy đủ trên Ubuntu WSL2, Python 3.11.18 và Docker Desktop 29.9.3. Image đo được 238 MB. Khi gửi SIGTERM, request đang chạy trả HTTP 200 và tiến trình thoát mã 0. `docker stop` thoát mã 0 sau 1,9 giây.

```text
  📋 Checklist Deliverable
     ✅ Dockerfile (multi-stage, < 500 MB)
     ✅ docker-compose.yml (agent + redis)
     ✅ .dockerignore
     ✅ Health check endpoint (GET /health)
     ✅ Readiness endpoint (GET /ready)
     ✅ API Key authentication
     ✅ Rate limiting
     ✅ Cost guard
     ✅ Config từ environment variables
     ✅ Structured logging
     ✅ Graceful shutdown
     ✅ Public URL ready (Railway / Render config)
----------------------------------------------------------------
  Result: 12/12 tiêu chí đạt · 41/41 checks passed
  🎉 PASS 12/12 — PRODUCTION READY! Deploy nào!
```

## AI log

- Nhờ Codex đọc repo và liệt kê phần còn thiếu, sau đó triển khai Part 6. Codex bổ sung cấu hình, auth, health/readiness, rate limit và cost guard dùng Redis, log JSON, xử lý shutdown qua Uvicorn, Docker/Compose và cấu hình Railway. Codex chạy script chấm trên Windows và kiểm tra riêng SIGTERM trong Linux. Chưa ghi nhận lượt tự kiểm tra của học viên.
- Nhờ Codex kiểm tra Railway, chạy các ví dụ, thu thập benchmark và hoàn thiện báo cáo. Codex sửa Dockerfile observability, lấy số liệu từ các lượt chạy, lưu dữ liệu gốc và sửa knowledge base dựa trên kết quả eval. Codex chạy lại bản grader đầy đủ trong WSL2 với Docker và ghi kết quả ở Part 6. Học viên cần đọc lại kết quả và thực hiện lượt tự kiểm tra trước khi nộp.
