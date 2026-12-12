import http from 'k6/http';
import { check, sleep } from 'k6';

const BASE_URL = __ENV.BASE_URL || 'https://klids-man.store';
const TEST_EMAIL = __ENV.TEST_EMAIL || '';
const TEST_PASSWORD = __ENV.TEST_PASSWORD || '';

export const options = {
  stages: [
    { duration: '20s', target: 10 }, // subida suave a 10 usuarios
    { duration: '40s', target: 25 }, // carga sostenida de 25 usuarios
    { duration: '20s', target: 0 },  // bajada
  ],
  thresholds: {
    http_req_failed: ['rate<0.02'],
    http_req_duration: ['p(95)<1200'],
  },
};

function extraerCsrf(html) {
  const match = html.match(/name="csrfmiddlewaretoken"\s+value="([^"]+)"/);
  return match ? match[1] : '';
}

export default function () {
  const loginPage = http.get(`${BASE_URL}/login/`);
  check(loginPage, { 'GET /login/ 200': (r) => r.status === 200 });

  if (TEST_EMAIL && TEST_PASSWORD) {
    const csrf = extraerCsrf(loginPage.body);
    const loginRes = http.post(
      `${BASE_URL}/login/`,
      {
        csrfmiddlewaretoken: csrf,
        username: TEST_EMAIL,
        password: TEST_PASSWORD,
      },
      {
        headers: { Referer: `${BASE_URL}/login/` },
      }
    );

    check(loginRes, {
      'login exitoso (200 o 302)': (r) => r.status === 200 || r.status === 302,
    });

    const inicioRes = http.get(`${BASE_URL}/`);
    check(inicioRes, { 'GET / 200': (r) => r.status === 200 });

    const matRes = http.get(`${BASE_URL}/materiales/`);
    check(matRes, { 'GET /materiales/ 200 o 403': (r) => r.status === 200 || r.status === 403 });
  }

  sleep(1);
}
