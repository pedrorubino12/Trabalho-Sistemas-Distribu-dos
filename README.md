# Sistema Distribuído de Monitoramento Agrícola

Repositório do trabalho de **Sistemas Distribuídos** — arquitetura em microsserviços conteinerizados (**Docker Compose**) para monitoramento de estufa/horticultura com controle de acesso via **JWT**, séries temporais no **InfluxDB 2**, armazenamento de imagens em **SeaweedFS (S3)** e processamento de visão computacional (**YOLOv8 + Tesseract OCR**).

> Para detalhes completos das regras de negócio, EXIF/UTC e requisitos de avaliação, consulte o [CONTEXTO.md](./CONTEXTO.md).

---

## 1. Arquitetura e Isolamento de Rede

```text
[ Navegador / Bruno ]
         │
         ▼ (Porta 80 - Única porta pública em produção)
   [ Nginx Gateway ]
    ├── /            ──► Frontend estático (web/index.html, web/app.js)
    ├── /api/auth/   ──► [ auth:8000 ]   ──► PostgreSQL 17 (banco: auth)
    └── /api/dados/  ──► [ dados:8000 ]  ──► PostgreSQL 17 (banco: dados)
                              │   │   │
                              │   │   └────► InfluxDB 2 OSS (influx-dev ou VPS Professor)
                              │   └────────► SeaweedFS S3 (:8333, bucket: fotos)
                              └────────────► [ visao:8000 ] (apenas rede interna)
```

- Todos os contêineres operam na rede bridge isolada `interna`.
- **Apenas o `nginx` (`80:80`)** expõe porta pública por padrão (`client_max_body_size 20M`).
- `postgres`, `seaweedfs`, `auth`, `dados` e `visao` **não expõem portas** para o host.
- `influx-dev` (`127.0.0.1:8086:8086`) só sobe quando o perfil `dev` é ativado (`--profile dev`).

---

## 2. Setup Rápido (Desenvolvimento Local)

### 2.1. Configurar variáveis de ambiente
```bash
cp .env.example .env
```
*(O arquivo `.env` já está no `.gitignore` e nunca deve ser commitado.)*

### 2.2. Subir todos os serviços (incluindo InfluxDB local de testes)
```bash
docker compose --profile dev up --build -d
docker compose ps
```
> **Nota:** Se a porta `80` do seu Linux já estiver ocupada por Apache, Nginx local ou outro container Docker, pare o serviço conflitante antes de subir (`sudo ss -tulpn | grep :80`).

### 2.3. Criar o bucket `fotos` no SeaweedFS (necessário na primeira vez)
```bash
echo "s3.bucket.create -name fotos" | docker compose exec -T seaweedfs weed shell
echo "s3.bucket.list" | docker compose exec -T seaweedfs weed shell
```

### 2.4. Criar o primeiro usuário administrador (bootstrap)
```bash
docker compose exec auth python criar_usuario.py
```

### 2.5. Testar as rotas básicas pelo Gateway
```bash
curl -i http://localhost/api/auth/
curl -i http://localhost/api/dados/
```

---

## 3. Contratos dos Microsserviços

### 3.1. `auth` (`/api/auth/` -> `http://auth:8000/`)
| Método e Rota Externa | Descrição |
| :--- | :--- |
| `GET /api/auth/` | Healthcheck básico (`{"status": "ok"}`). |
| `POST /api/auth/registrar` | Cadastro aberto de usuário com papel fixo `"cliente"` (`login` de 3–50 chars, `senha` de 8–72 chars). Retorna `201 Created` (`409` se duplicado). |
| `POST /api/auth/usuarios` | Cadastro autenticado (exige Bearer JWT com `papel: "administrador"`), aceitando `"cliente"` ou `"administrador"`. |
| `POST /api/auth/login` | Valida credenciais (`bcrypt`) e retorna `{"token": "<JWT>", "papel": "..."}`. |

- **JWT emitido (`HS256`):** assinado com `JWT_SECRET`, contendo `sub` (login), `papel` (`cliente` ou `administrador`) e `exp` (validade de 2 horas).
- **Header esperado nas rotas protegidas:** `Authorization: Bearer <token>`.

### 3.2. `dados` (`/api/dados/` -> `http://dados:8000/`)
| Método e Rota Externa | Descrição |
| :--- | :--- |
| `GET /api/dados/` | Healthcheck básico (`{"status": "ok"}`). |
| `GET /api/dados/leituras?inicio=...&fim=...` | Rota protegida por JWT; consulta leituras do InfluxDB (`temperature`, `humidity`, `pressure`, `rssi`) no período e converte para UTC (assumindo `America/Sao_Paulo` se vier sem fuso). |

### 3.3. `visao` (interno em `http://visao:8000`, sem rota no Nginx)
| Método e Rota Interna | Descrição |
| :--- | :--- |
| `GET /` e `GET /health` | Healthcheck do serviço (`visao`). |
| `POST /analisar` | Recebe multipart `arquivo` (imagem), aplica `ImageOps.exif_transpose`, executa `YOLOv8` (`yolov8n.pt`) nas classes COCO `41` (`cup`), `58` (`potted plant`) e `75` (`vase`) e roda `Tesseract OCR` (`lang="por"`) em cada recorte detectado. Retorna `{"deteccoes": [{"classe", "confianca", "texto_lido"}]}`. |

### 3.4. Frontend (`web/`)
- Servido na raiz `/` pelo Nginx (`web/index.html` e `web/app.js`).
- Inclui login, cadastro aberto de cliente, cadastro de usuários por administradores e consulta de leituras por intervalo de data/hora.

---

## 4. Referência Rápida de Infraestrutura Interna

- **PostgreSQL (`postgres:5432`):** bancos `auth` (`usuarios`) e `dados` (`fotos`, `deteccoes`) definidos em [`postgres/init.sql`](./postgres/init.sql).
- **SeaweedFS S3 (`http://seaweedfs:8333`, bucket `fotos`):** configurado em [`seaweedfs/s3.json`](./seaweedfs/s3.json) com as chaves do `.env.example`:
  - Escrita (`S3_WRITE_KEY=CHAVE_E`, `S3_WRITE_SECRET=SEGREDO_E`): permissão `Write:fotos`.
  - Leitura (`S3_READ_KEY=CHAVE_L`, `S3_READ_SECRET=SEGREDO_L`): permissões `Read:fotos` e `List:fotos`.
- **InfluxDB 2:** parametrizado via `INFLUX_URL`, `INFLUX_ORG`, `INFLUX_BUCKET` e `INFLUX_TOKEN`.

---

## 5. Transição para Avaliação (InfluxDB Real na VPS do Professor)

Na demonstração/avaliação oficial, o sistema **não deve subir o `influx-dev`** e deve apontar para a instância real do InfluxDB fornecida pelo professor:

1. Edite o arquivo `.env` local atualizando:
   ```env
   INFLUX_URL=http://<IP_OU_DOMINIO_VPS>:8086
   INFLUX_ORG=<ORG_DO_PROFESSOR>
   INFLUX_BUCKET=horticultura
   INFLUX_TOKEN=<TOKEN_SOMENTE_LEITURA>
   ```
   *(Recomendado também definir senhas/segredos fortes em `POSTGRES_PASSWORD` e `JWT_SECRET`.)*

2. Derrube o ambiente de desenvolvimento e suba **sem `--profile dev`**:
   ```bash
   docker compose --profile dev down
   docker compose up --build -d
   ```

3. Caso o volume `swdata` tenha sido recriado do zero, recrie o bucket `fotos`:
   ```bash
   echo "s3.bucket.create -name fotos" | docker compose exec -T seaweedfs weed shell
   ```
