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
- **Usuários**: contas próprias, criadas só pela linha de comando (não há
  cadastro público), senha com scrypt, sessão por cookie HttpOnly. Todo
  usuário vê os dados e pode mudar os parâmetros.
- **Parâmetros** (botão no painel): altura do sensor, altura máxima (100%) e
  mínima (alerta) da água, capacidade em litros, prazo do aviso de falta de
  leitura e ajuste do termistor. São gravados só os valores brutos (distância
  a 20 °C e temperatura do ar), então o histórico é recalculado.
- **Leituras antigas** (> 24 h) não são exibidas; o estado do sensor fica
  `ok`, `stale` (sem leitura há mais de 10 min, ajustável) ou `no_data`.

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

A porta é publicada só em `127.0.0.1:8020`, atrás do Nginx/HestiaCP.

## Publicação no domínio do BombaWeb

O app fica em `https://bombaweb.armazemdedados.net.br/cisterna/`, em
contêiner e banco próprios. O BombaWeb não é alterado: o modelo HTTPS dele
já inclui os arquivos `nginx.ssl.conf_*` do domínio. No servidor, com este
diretório em `/opt/medidor-nivel`:

```bash
cd /opt/medidor-nivel
docker compose up -d --build
curl -fsS http://127.0.0.1:8020/api/health

install -o root -g root -m 0644 deploy/hestia/cisterna.conf \
  /home/elias/conf/web/bombaweb.armazemdedados.net.br/nginx.ssl.conf_cisterna
nginx -t && systemctl reload nginx
curl -fsS https://bombaweb.armazemdedados.net.br/cisterna/api/health
```

Cadastre o sensor dentro do contêiner:

```bash
docker exec medidor-nivel python -m backend.app.admin sensor-add cisterna-1 150.0
```

Crie as contas do painel (a senha é pedida duas vezes, sem aparecer); para
trocar a senha, use `user-password` no lugar de `user-add`:

```bash
docker exec -it medidor-nivel python -m backend.app.admin user-add elias
```

No `secrets.h`, use
`SERVER_URL "https://bombaweb.armazemdedados.net.br/cisterna"` (sem barra
final) e compile o firmware com `-DUSE_HTTPS`.

O cookie de sessão fica restrito a `/cisterna/` (`MEDIDOR_COOKIE_PATH` no
`compose.yaml`). Para usar um domínio próprio, com os modelos `medidor.tpl`
e `medidor.stpl`, mude esse valor para `/`.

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
| POST | `/api/readings` | Bearer (token do sensor) | Ingere `{"distance_cm": ..., "air_temp_c": ...}` (temperatura opcional) |
| GET | `/api/level` | Sessão | Leitura mais recente com nível |
| GET | `/api/history` | Sessão | Leituras das últimas 24 h |
| GET | `/api/status` | Sessão | Estado do sensor (ok/stale/no_data) |
| GET | `/api/health` | Pública | Saúde + sensores cadastrados |
| GET | `/api/firmware/{versão}` | Bearer (token do sensor) | Baixa o firmware publicado (OTA) |
| GET/PUT | `/api/settings` | Sessão | Consulta e altera os parâmetros |
| POST | `/api/auth/login` | — | Cria sessão |
| GET/POST | `/api/auth/session`, `/api/auth/logout` | Sessão | Consulta e encerra sessão |
