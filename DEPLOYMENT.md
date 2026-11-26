# Deployment Information

## Public URL

https://just-optimism-production-a991fe2b.up.railway.app

## Platform

Railway, service `just-optimism`, môi trường `production`. Bản deploy ngày 26/11/2026 dùng Dockerfile Python trong `06-lab-complete/`. Railway báo SUCCESS sau khi build đúng thư mục và Uvicorn lắng nghe cổng 8080.

Bản build trước lấy Dockerfile Go ở gốc repo và dừng ở lỗi `go.mod file not found`. Bản đã chạy được upload với thư mục ứng dụng làm gốc. Nếu chuyển sang tự động deploy từ GitHub, commit code Part 6 trên nhánh kết nối và đặt Root Directory thành `/06-lab-complete`, Railway Config File thành `/06-lab-complete/railway.toml`.

## Test Commands

```bash
BASE=https://just-optimism-production-a991fe2b.up.railway.app
read -rsp 'Agent API key: ' AGENT_API_KEY; echo
curl -sS -o /dev/null -w '%{http_code}\n' "$BASE/health"
curl -sS -o /dev/null -w '%{http_code}\n' "$BASE/ready"
curl -sS -o /dev/null -w '%{http_code}\n' -X POST "$BASE/ask" \
  -H 'Content-Type: application/json' -d '{"question":"Hello"}'
curl -sS -o /dev/null -w '%{http_code}\n' -X POST "$BASE/ask" \
  -H 'Content-Type: application/json' -H "X-API-Key: $AGENT_API_KEY" \
  -d '{"question":"Hello"}'
unset AGENT_API_KEY
```

| Phép thử | Đo được | Yêu cầu CP6 |
|---|---:|---:|
| GET /health | 200 | 200 |
| GET /ready | 200 | 200 |
| POST /ask thiếu key | 401 | 401 |
| POST /ask có key | 200 | 200 |

Kiểm tra lại ngày 26/11/2026 (GMT+7) sau khi kết nối Redis. Railway báo SUCCESS cho deployment `2dabb00a-0553-4491-b348-3666fc1860d6`.

## Environment Variables

- `AGENT_API_KEY` đã đặt trên Railway.
- `PORT` do Railway cấp. Log khởi động ghi nhận cổng 8080.
- `ENVIRONMENT=production` được đặt trên Railway.
- `REDIS_URL` tham chiếu tới biến `REDIS_URL` của dịch vụ Redis trong cùng project. Agent kết nối qua mạng riêng Railway.

## Screenshots

- `screenshots/dashboard.png` cần chụp từ dashboard Railway của dự án.
- [screenshots/running.png](screenshots/running.png) là ảnh endpoint công khai `/health`.
- `screenshots/test.png` cần chụp lại sau khi bốn phép thử trả đúng mã yêu cầu.
