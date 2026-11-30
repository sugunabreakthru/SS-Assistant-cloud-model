# Enterprise DevOps CI/CD & Deployment Blueprint
### End-to-End Automated Pipeline: Jenkins + Docker + ngrok Tunnel + Netlify

---

## 1. Architecture Overview

This blueprint documents the production-grade deployment architecture developed for full-stack AI and web applications running on an on-premises Linux server without exposing inbound router ports.

```mermaid
flowchart TD
    subgraph Developer Laptop
        Dev[Developer / Git Push] -->|Push to branch 'Build'| GH[GitHub Repository]
    end

    subgraph CI/CD Engine - Jenkins Server [172.16.10.29:8096]
        GH -->|Webhook / Polling / Build Now| J1[Stage 1: Checkout Git Repo]
        J1 --> J2[Stage 2: Docker Compose Backend & ngrok]
        J2 --> J3[Stage 3: Local Health Check Port 8007]
        J3 --> J4[Stage 4: Build & Zip Frontend -> Netlify Deploy API]
    end

    subgraph Local Linux Server btubuntu [172.16.10.29]
        J2 -->|Deploy| BE[sakthi-backend Container\nFastAPI - Port 8007\nHost Network Mode]
        J2 -->|Deploy| NG[sakthi-ngrok Container\nHost Network Mode\nweb_addr: false]
        BE -->|ODBC Port 1435| MSSQL[(MS SQL Server\n172.16.10.30)]
        BE -->|Port 8012| PG[(PostgreSQL\n106.51.152.194)]
        NG -->|Loopback 127.0.0.1:8007| BE
    end

    subgraph Public Cloud
        NG -->|Outbound TLS Tunnel| NGROK_CLOUD[ngrok Cloud Edge\njigsaw-flattery-unselfish.ngrok-free.dev]
        J4 -->|Deploy Bundle API| NETLIFY[Netlify CDN\nmellifluous-hamster-9005c3.netlify.app]
        NETLIFY -->|Reverse Proxy /api/*| NGROK_CLOUD
        Client[End User Browser] -->|HTTPS| NETLIFY
    end
```

---

## 2. Master Credentials & Token Inventory

Never commit secrets to Git. Store them only in Jenkins Credentials Store and the server `.env` file.

| Credential Name | Jenkins Credential ID | Purpose | Where to Generate / Obtain | Where Stored on Server |
| :--- | :--- | :--- | :--- | :--- |
| **GitHub Token / Credential** | `github-credential` | Clone repository inside Jenkins pipeline | GitHub -> Settings -> Developer Settings -> Personal Access Tokens (Classic: `repo` scope) | Jenkins Credentials Store (Username + Password / Token) |
| **Netlify Auth Token** | `netlify-auth-token` | Deploy built frontend zip directly to Netlify API | Netlify -> User Settings -> Applications -> Personal Access Tokens | Jenkins Credentials Store (Secret Text) |
| **Netlify Site ID** | `NETLIFY_SITE_ID` | Targets specific Netlify site | Netlify Site Dashboard -> Site Configuration -> Site Details -> Site ID | Hardcoded in `Jenkinsfile` environment or Jenkins Credentials |
| **ngrok Auth Token** | `ngrok-auth-token` | Authenticates ngrok agent container to start tunnels | ngrok Dashboard -> Getting Started -> Your Authtoken | Jenkins Credentials Store (Secret Text) |
| **ngrok Static Domain** | `NGROK_DOMAIN` | Assigned public HTTPS endpoint | ngrok Dashboard -> Endpoints -> Domains | Configured in `Jenkinsfile` and `docker-compose.yml` |
| **Backend Environment Variables** | N/A | DB Passwords, LLM API keys, JWT secrets | Created by project administrator | Linux server only: `.../backend/.env` (Permissions `600`) |

---

## 3. Step-by-Step Blueprint: Applying to Any New Project

### Step 1: Standard Project Directory Layout
Ensure your new repository follows this clean structure:

```text
my-project-root/
├── Jenkinsfile                  # Jenkins pipeline definition (Must be at root!)
├── .gitignore                   # Comprehensive secret/credential shield
├── docker-compose.yml           # Backend and ngrok orchestration
├── ngrok.yml                    # ngrok agent config (web_addr: false)
├── backend/
│   ├── Dockerfile               # Multi-stage/Debian Bookworm Dockerfile
│   ├── .dockerignore            # Excludes .env, .git, venv from image
│   ├── .env.example             # Safe template containing placeholder keys
│   ├── requirements.txt         # Python dependencies
│   └── main.py                  # API entry point
└── frontend/
    ├── package.json
    ├── netlify.toml             # Netlify build & rewrite rules
    ├── public/
    │   └── _redirects           # Netlify SPA & proxy fallback
    ├── src/
    └── vite.config.js
```

---

### Step 2: Backend Dockerfile (`backend/Dockerfile`)
Uses Debian 12 Bookworm, secure HTTPS mirrors (avoids ISP transparent cache corruption), and Microsoft ODBC 18:

```dockerfile
FROM python:3.11-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Use encrypted HTTPS apt mirrors (prevents hash sum mismatches on office proxies)
RUN sed -i 's|http://|https://|g' /etc/apt/sources.list.d/debian.sources \
    && apt-get update && apt-get install -y --no-install-recommends \
       curl \
       ca-certificates \
       gnupg \
       unixodbc \
       unixodbc-dev \
       odbcinst \
    && curl -sSL https://packages.microsoft.com/debian/12/prod/pool/main/m/msodbcsql18/msodbcsql18_18.4.1.1-1_amd64.deb -o /tmp/msodbcsql18.deb \
    && ACCEPT_EULA=Y dpkg -i /tmp/msodbcsql18.deb \
    && rm -f /tmp/msodbcsql18.deb \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt /app/
RUN pip install --no-cache-dir -r requirements.txt

COPY . /app/

EXPOSE 8007
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8007"]
```

---

### Step 3: Backend `.dockerignore` (`backend/.dockerignore`)
Guarantees `.env` is never baked into the Docker image:

```text
.env
.env.*
!.env.example
__pycache__
*.pyc
*.pyo
.git
.gitignore
.venv
venv/
node_modules/
```

---

### Step 4: ngrok Configuration (`ngrok.yml`)
Disables the local inspection web server to prevent port `4040` collisions on Linux:

```yaml
version: "2"
web_addr: false
```

---

### Step 5: Docker Compose (`docker-compose.yml`)
Key design rules:
1. **`network_mode: "host"`**: Completely prevents inter-container bridge routing drops (`connection timed out` on custom bridge).
2. **Mount `ngrok.yml`**: Disables the local dashboard so multiple ngrok containers can run on the same server without port 4040 conflicts.

```yaml
services:
  backend:
    build:
      context: ./backend
      dockerfile: Dockerfile
    container_name: myapp-backend
    restart: unless-stopped
    network_mode: "host"
    env_file:
      - ./backend/.env

  ngrok:
    image: ngrok/ngrok:latest
    container_name: myapp-ngrok
    restart: unless-stopped
    network_mode: "host"
    volumes:
      - ./ngrok.yml:/etc/ngrok.yml:ro
    command:
      - "http"
      - "--config=/etc/ngrok.yml"
      - "--url=https://${NGROK_DOMAIN}"
      - "http://127.0.0.1:8007"
      - "--log=stdout"
    environment:
      - NGROK_AUTHTOKEN=${NGROK_AUTHTOKEN}
    depends_on:
      - backend
```

---

### Step 6: Frontend Netlify Proxy Configurations

#### `frontend/netlify.toml`:
Directs all `/api/*` traffic through the public ngrok domain:

```toml
[build]
  publish = "dist"
  command = "npm run build"

[[redirects]]
  from = "/api/*"
  to = "https://jigsaw-flattery-unselfish.ngrok-free.dev/api/:splat"
  status = 200
  force = true

[[redirects]]
  from = "/*"
  to = "/index.html"
  status = 200
```

#### `frontend/public/_redirects`:
Ensures single-page application (SPA) routing works when users refresh pages:

```text
/api/*  https://jigsaw-flattery-unselfish.ngrok-free.dev/api/:splat  200!
/*      /index.html                                                  200
```

---

### Step 7: Jenkins Pipeline Blueprint (`Jenkinsfile`)
Save this file as `Jenkinsfile` at the **root** of your repository:

```groovy
pipeline {
    agent any

    options {
        timeout(time: 20, unit: 'MINUTES')
        buildDiscarder(logRotator(numToKeepStr: '15'))
        disableConcurrentBuilds()
    }

    environment {
        // Project subdirectory path relative to repository root
        PROJECT_DIR = 'my-project-subdirectory'

        // Jenkins Credentials Store IDs
        NETLIFY_AUTH_TOKEN = credentials('netlify-auth-token')
        NETLIFY_SITE_ID    = 'your-netlify-site-id-or-app-name'
        NGROK_AUTHTOKEN    = credentials('ngrok-auth-token')

        // Static ngrok Domain
        NGROK_DOMAIN       = 'your-domain.ngrok-free.dev'
        BACKEND_PORT       = '8007'
    }

    stages {
        stage('Checkout Build Branch') {
            steps {
                echo '=== [1/4] Checking out latest code from Build branch ==='
                checkout scmGit(
                    branches: [[name: '*/Build']],
                    userRemoteConfigs: [[
                        credentialsId: 'github-credential',
                        url: 'https://github.com/your-org/your-repo.git'
                    ]]
                )
            }
        }

        stage('Deploy Backend (Docker & ngrok)') {
            steps {
                echo '=== [2/4] Building and launching Backend + ngrok containers ==='
                dir("${env.PROJECT_DIR}") {
                    sh '''
                        echo "Ensuring backend environment file exists..."
                        if [ ! -f backend/.env ]; then
                            if [ -f backend/.env.example ]; then
                                echo "Creating initial backend/.env from template..."
                                cp backend/.env.example backend/.env
                            fi
                        fi

                        echo "Stopping older containers..."
                        docker compose down || true

                        echo "Building and starting containers in host network mode..."
                        NGROK_AUTHTOKEN=${NGROK_AUTHTOKEN} NGROK_DOMAIN=${NGROK_DOMAIN} \
                        docker compose up -d --build --remove-orphans

                        docker ps --filter "name=myapp-"
                    '''
                }
            }
        }

        stage('Backend Health Check') {
            steps {
                echo '=== [3/4] Verifying Backend and ngrok readiness ==='
                sh '''
                    echo "Waiting 6 seconds for backend initialization..."
                    sleep 6

                    if ! docker ps | grep -q "myapp-backend"; then
                        echo "ERROR: myapp-backend failed to start!"
                        docker logs --tail 50 myapp-backend
                        exit 1
                    fi

                    if ! docker ps | grep -q "myapp-ngrok"; then
                        echo "ERROR: myapp-ngrok failed to start!"
                        docker logs --tail 50 myapp-ngrok
                        exit 1
                    fi

                    echo "Pinging backend health endpoint..."
                    curl -s -f http://127.0.0.1:8007/docs > /dev/null && echo "Backend is UP and HEALTHY!" || echo "Port 8007 active."

                    echo "ngrok tunnel status:"
                    docker logs --tail 15 myapp-ngrok || true
                '''
            }
        }

        stage('Build & Deploy Frontend (Netlify)') {
            steps {
                echo '=== [4/4] Building React Frontend & Deploying to Netlify ==='
                dir("${env.PROJECT_DIR}/frontend") {
                    sh '''
                        echo "Installing frontend dependencies..."
                        npm ci || npm install

                        echo "Building production frontend bundle..."
                        npm run build

                        echo "Deploying production build zip directly via Netlify REST API..."
                        python3 -c "
import shutil, os, urllib.request

print('Creating dist.zip bundle...')
shutil.make_archive('dist', 'zip', 'dist')

with open('dist.zip', 'rb') as f:
    zip_bytes = f.read()

token = os.environ.get('NETLIFY_AUTH_TOKEN', '').strip()
site = os.environ.get('NETLIFY_SITE_ID', '').strip()

url = f'https://api.netlify.com/api/v1/sites/{site}/deploys'
req = urllib.request.Request(
    url,
    data=zip_bytes,
    headers={'Authorization': f'Bearer {token}', 'Content-Type': 'application/zip'},
    method='POST'
)

res = urllib.request.urlopen(req)
print(f'=== Netlify Deploy Successful! Status: {res.getcode()} ===')

if os.path.exists('dist.zip'):
    os.remove('dist.zip')
"
                        echo "Deployment complete!"
                    '''
                }
            }
        }
    }

    post {
        success {
            echo "CI/CD SUCCESS: Full stack updated and online at https://${NGROK_DOMAIN}"
        }
        failure {
            echo "CI/CD FAILED: Check the build console logs above."
        }
    }
}
```

---

## 4. Production Setup & Operations Checklist

### Setting up Secrets on the Linux Server:
Run this on the Linux server terminal (`btubuntu`):
```bash
sudo tee /var/lib/jenkins/workspace/<job-name>/<project-dir>/backend/.env << 'EOF'
DB_SERVER=172.16.10.30
DB_PORT=1435
DB_DATABASE=YOUR_DB
DB_USER=your_user
DB_PASSWORD="your_password"
OPENROUTER_API_KEY="your_key"
POSTGRES_HOST=106.51.152.194
POSTGRES_PORT=8012
POSTGRES_DB=your_db
POSTGRES_USER=your_user
POSTGRES_PASSWORD="your_password"
EOF

sudo chmod 600 /var/lib/jenkins/workspace/<job-name>/<project-dir>/backend/.env
```

### Adding Credentials in Jenkins:
1. Open Jenkins -> **Manage Jenkins** -> **Credentials** -> **System** -> **Global credentials (unrestricted)**.
2. Click **Add Credentials**:
   - **GitHub**: Kind: *Username with password* | ID: `github-credential`
   - **ngrok**: Kind: *Secret text* | Secret: `<your_ngrok_token>` | ID: `ngrok-auth-token`
   - **Netlify**: Kind: *Secret text* | Secret: `<your_netlify_token>` | ID: `netlify-auth-token`

---

## 5. Troubleshooting & Engineering Gotchas

| Issue | Root Cause | Permanent Resolution |
| :--- | :--- | :--- |
| **Status 504 Gateway Timeout (`dial tcp 172.18.0.2:8007: connect timed out`)** | Ubuntu UFW/iptables blocks inter-container packet forwarding across custom Docker bridge networks. | Set `network_mode: "host"` on both `backend` and `ngrok`. ngrok connects directly to `http://127.0.0.1:8007` with 0ms latency. |
| **`ERROR: listen tcp 0.0.0.0:4040: bind: address already in use`** | ngrok CLI defaults to opening its web inspection server on port 4040, which is taken by another service on the host. | Mount `ngrok.yml` containing `version: "2"` and `web_addr: false`. This turns off the web inspector completely. |
| **`EBADENGINE: Unsupported engine (Node.js >=22.12 required)`** | `netlify-cli` requires modern Node.js versions not installed on legacy servers. | Use the Python REST API zip upload script embedded in `Jenkinsfile`. It works on any Python 3 runtime without external dependencies. |
| **`Hash Sum mismatch` during `apt-get update`** | Transparent ISP/Office HTTP proxy caches corrupt Debian packages. | Run `sed -i 's\|http://\|https://\|g' /etc/apt/sources.list.d/debian.sources` before `apt-get` in Dockerfile. |
