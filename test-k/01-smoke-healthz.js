import http from 'k6/http';
import { check, sleep } from 'k6';

const BASE_URL = __ENV.BASE_URL || 'https://klids-man.store';

export const options = {
  vus: 2,
  duration: '15s',
  thresholds: {
    http_req_failed: ['rate<0.01'],   // menos de 1% de errores
    http_req_duration: ['p(95)<500'], // 95% de peticiones bajo 500ms
  },
};

export default function () {
  const resHealth = http.get(`${BASE_URL}/healthz/`);
  check(resHealth, {
    'healthz status 200': (r) => r.status === 200,
  });

  const resLogin = http.get(`${BASE_URL}/login/`);
  check(resLogin, {
    'login status 200': (r) => r.status === 200,
    'contiene formulario': (r) => r.body.includes('csrfmiddlewaretoken'),
  });

  sleep(1);
}
