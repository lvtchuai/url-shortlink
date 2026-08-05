import http from 'k6/http';
import { check } from 'k6';

// Kịch bản tải tăng dần theo 3 giai đoạn
export const options = {
  stages: [
    { duration: '1m', target: 50 },   // hâm nóng: lên 50 người dùng ảo
    { duration: '3m', target: 300 },  // tải cao: 300 VU -> CPU tăng -> HPA scale
    { duration: '1m', target: 0 },    // hạ tải: HPA sẽ giảm pod dần
  ],
  thresholds: {
    http_req_duration: ['p(95)<800'], // p95 nên dưới 800ms (đặt mục tiêu để đánh giá)
  },
};

const BASE = __ENV.BASE_URL || 'http://localhost:8000';

export default function () {
  const res = http.get(`${BASE}/healthz`);
  check(res, { 'status is 200': (r) => r.status === 200 });
}