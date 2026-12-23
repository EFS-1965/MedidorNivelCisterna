# Servidor — Medidor de Nível de Cisterna

Servidor **independente** do BombaWeb (que serve apenas como referência de
arquitetura: FastAPI + SQLite + React/Vite + Docker). Recebe as leituras do
HC-SR04 via ESP32-C3, calcula o nível e exibe o nível atual + gráfico das
últimas 24 horas.

## Arquitetura

```
ESP32-C3 (HC-SR04) --WiFi/HTTPS--> POST /api/readings (Bearer token)
                                            |
                                            v
                        FastAPI + SQLite (nível = altura - distância)
                                            |
                                            v
                        React: nível atual + gráfico 24 h (sessão por cookie)
```

- **Dispositivo**: autentica com token de sensor (gerado no cadastro),
  envia apenas `distance_cm`. O servidor converte para nível usando a
  altura cadastrada.
- **Usuários**: cadastro/login próprios, senha com scrypt, sessão por cookie
  HttpOnly. Qualquer usuário cadastrado vê os dados.
- **Leituras antigas** (> 24 h) não são exibidas; o estado do sensor fica
  `ok` (≤ 10 min), `stale` ou `no_data`.

## Executar localmente

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r backend/requirements.txt
uvicorn backend.app.main:app --reload --port 8000
```

Frontend em outro terminal:

```bash
cd frontend
npm install
npm run dev   # http://localhost:5173 (proxy /api -> :8000)
```

## Docker

```bash
docker compose up -d --build
curl http://127.0.0.1:8020/api/health
```

A porta é publicada só em `127.0.0.1:8020` — atrás de um proxy reverso
(Nginx/HestiaCP, como no BombaWeb) com HTTPS. Os modelos persistentes
estão em `deploy/hestia/`.

## Cadastrar um sensor (e obter o token)

```bash
python3 -m backend.app.admin sensor-add cisterna-1 150.0
```

O `150.0` é a altura do sensor acima do fundo da cisterna, em cm. O token
é exibido uma única vez: configure-o em `firmware/MedidorNivelCisterna/secrets.h`
(`DEVICE_TOKEN`).

## Verificação

```bash
python3 -m unittest discover -s backend/tests -v
npm run build --prefix frontend
```

## Endpoints

| Método | Rota | Autenticação | Descrição |
|---|---|---|---|
| POST | `/api/readings` | Bearer (token do sensor) | Ingere `{"distance_cm": ...}` |
| GET | `/api/level` | Sessão | Leitura mais recente com nível |
| GET | `/api/history` | Sessão | Leituras das últimas 24 h |
| GET | `/api/status` | Sessão | Estado do sensor (ok/stale/no_data) |
| GET | `/api/health` | Pública | Saúde + sensores cadastrados |
| POST | `/api/auth/register` | — | Cria usuário |
| POST | `/api/auth/login` | — | Cria sessão |
| GET/POST | `/api/auth/session`, `/api/auth/logout` | Sessão | Consulta e encerra sessão |
