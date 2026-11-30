# Enterprise DevOps Architecture & Pipeline Blueprint
### Conceptual Guide: Jenkins CI/CD + Docker + ngrok Secure Tunnel + Netlify Edge

---

## 1. High-Level Architectural Concept

The goal of this architecture is to deliver a **fully automated, highly secure CI/CD pipeline** for modern web applications where:
- The **Frontend** is globally distributed on a serverless edge CDN (Netlify) with SSL/HTTPS.
- The **Backend** runs on an internal, private on-premises Linux server without exposing any router ports or public IP addresses.
- The **Database** remains strictly isolated inside the private corporate local area network (LAN).
- All deployments are **100% automated** by Jenkins upon pushing code to GitHub.

```mermaid
flowchart TD
    subgraph 1. Code & Version Control
        A[Developer Laptop] -->|Git Push| B[GitHub Repository - Branch: Build]
    end

    subgraph 2. Continuous Integration & Deployment Engine
        B -->|Webhook / Build Trigger| C[Jenkins CI/CD Server]
        C -->|Stage 1| D[Pull Latest Code from GitHub]
        C -->|Stage 2| E[Orchestrate Docker Backend & ngrok Tunnel]
        C -->|Stage 3| F[Automated Health & Readiness Check]
        C -->|Stage 4| G[Build Frontend & Upload to Netlify Edge CDN]
    end

    subgraph 3. Private Infrastructure - On-Premises Linux Server
        E --> H[Docker Backend Service\nFastAPI Application]
        E --> I[Docker Tunnel Service\nngrok Secure Agent]
        H <-->|Private LAN Traffic| J[(Corporate Databases\nMS SQL & PostgreSQL)]
        I <-->|Internal Host Loopback\n127.0.0.1| H
    end

    subgraph 4. Public Cloud & Edge Delivery
        I <==>|Encrypted Outbound TLS Tunnel| K[ngrok Global Cloud Edge]
        G --> L[Netlify Edge CDN\nHosted React SPA]
        L -->|Proxy /api/* requests| K
        M[End Users] -->|Access HTTPS URL| L
    end
```

---

## 2. Core Components & Their Responsibilities

### Component A: GitHub (Source Code Management)
- **Role**: Houses the source code for both frontend and backend.
- **Rule**: Acts as the single source of truth for application code and CI/CD instructions. It **never** contains passwords, API tokens, or `.env` files.

### Component B: Jenkins (CI/CD Automation Engine)
- **Role**: The conductor that automates building, packaging, verifying, and deploying.
- **Responsibilities**:
  - Pulls fresh code upon trigger.
  - Injects protected credentials from its secure credential vault into memory at runtime.
  - Rebuilds and restarts the containerized backend.
  - Verifies service health before proceeding.
  - Compiles the frontend application and transfers the production artifacts directly to Netlify.

### Component C: Docker (Containerized Application Runtime)
- **Role**: Standardizes and isolates the backend dependencies and runtime.
- **Key Architectural Concept (Host Networking)**:
  - By placing containers on the **Host Network**, services bypass internal virtual bridges.
  - The backend listens directly on the host's loopback interface (`127.0.0.1`), allowing internal tunnel processes to communicate with zero latency, zero packet loss, and zero firewall interference.

### Component D: ngrok (Secure Outbound Tunnel)
- **Role**: Securely connects the private backend to the public internet without port forwarding.
- **Key Architectural Concept**:
  - Instead of opening incoming ports on your corporate router (which exposes the server to internet scanners and attacks), the ngrok container establishes an **outbound, encrypted TLS connection** to the ngrok cloud.
  - External requests arriving at the assigned domain are streamed down this secure outbound channel and forwarded locally to the backend.
  - Local inspection dashboards are disabled to eliminate host port collisions.

### Component E: Netlify (Global CDN & Reverse Proxy)
- **Role**: Hosts the static frontend and acts as an intelligent API reverse proxy.
- **Key Architectural Concept (Proxy Rewriting)**:
  - Users interact only with the clean Netlify domain (e.g., `https://myapp.netlify.app`).
  - When the frontend makes an API call to `/api/query`, Netlify’s edge routers silently forward the request behind the scenes to the ngrok domain.
  - **Benefits**:
    - Avoids CORS (Cross-Origin Resource Sharing) browser restrictions.
    - Masks the backend tunnel domain from public view.
    - End-to-end HTTPS encryption everywhere.

---

## 3. Master Credential & Secret Management Strategy

To ensure strict enterprise security, credentials follow a clear hierarchy:

```mermaid
flowchart LR
    subgraph In Git - Public / Shared
        G1[Application Source Code]
        G2[CI/CD Workflow Logic]
        G3[Safe Environment Templates .env.example]
    end

    subgraph In Jenkins Vault - Controlled Access
        J1[GitHub Access Credentials]
        J2[Netlify API Deployment Token]
        J3[ngrok Authentication Token]
    end

    subgraph On Server Only - Restricted Permissions
        S1[Database Passwords]
        S2[AI / LLM API Keys]
        S3[Backend Secret Keys]
    end
```

### Detailed Token Breakdown

| Token / Secret | Purpose | Where It Is Created | Where It Lives | Why It Lives There |
| :--- | :--- | :--- | :--- | :--- |
| **GitHub Access Token** | Allows Jenkins to pull private repositories | GitHub Developer Settings | Jenkins Credentials Store | Kept in Jenkins so the CI/CD server can authenticate without storing plain passwords. |
| **ngrok Auth Token** | Connects the local ngrok agent to your ngrok account | ngrok Web Dashboard | Jenkins Credentials Store | Injected into the container dynamically at launch so it is never committed to Git. |
| **ngrok Static Domain** | Fixed public HTTPS URL for the tunnel | ngrok Web Dashboard (Domains) | Pipeline Configuration | Passed as a variable so the URL remains consistent across restarts. |
| **Netlify Personal Access Token** | Authenticates deployment scripts to upload site builds | Netlify User Settings | Jenkins Credentials Store | Allows the build pipeline to push frontend updates directly without human intervention. |
| **Netlify Site ID** | Identifies which specific site receives the frontend build | Netlify Site Configuration | Pipeline Configuration | Ensures deployment artifacts update the exact target site. |
| **Backend Environment Secrets** | DB passwords, LLM API keys, JWT tokens | System Administrator | Linux Server File System | Placed directly on the server host with restricted file permissions (`chmod 600`). Never touched by Git. |

---

## 4. End-to-End Operational Lifecycle (Step-by-Step Flow)

```mermaid
sequenceDiagram
    autonumber
    actor Dev as Developer
    participant Git as GitHub
    participant Jen as Jenkins
    participant Srv as Linux Server (Docker)
    participant Ngr as ngrok Cloud
    participant Net as Netlify
    actor User as End User

    Dev->>Git: Push code updates to branch 'Build'
    Git->>Jen: Trigger CI/CD Pipeline
    Jen->>Git: Pull latest code
    Jen->>Srv: Rebuild Backend & Restart Containers
    Srv->>Srv: Verify .env exists & launch in host network mode
    Srv->>Ngr: Establish outbound TLS tunnel
    Jen->>Srv: Run health check (HTTP GET /docs on port 8007)
    Jen->>Jen: Build React frontend production bundle
    Jen->>Net: Upload zip package via REST API
    Net-->>Jen: Deployment Verified (HTTP 200)
    
    Note over User,Net: Application is Live
    User->>Net: Opens web application
    User->>Net: Submits query to /api/*
    Net->>Ngr: Reverse proxies request to tunnel domain
    Ngr->>Srv: Delivers payload through outbound tunnel
    Srv->>Srv: Backend queries DB & processes LLM response
    Srv-->>Ngr: Returns JSON response
    Ngr-->>Net: Passes response back to CDN
    Net-->>User: Displays real-time data in UI
```

---

## 5. Architectural Principles & Lessons Learned

### Principle 1: Host Networking Over Custom Bridge Networks
- **Concept**: In Linux environments with active local firewalls (UFW or iptables), traffic between two containers on a virtual Docker bridge can be dropped by default forwarding rules, leading to **504 Gateway Timeouts**.
- **Solution**: Running both the backend and ngrok in **Host Network Mode** allows them to communicate locally over `127.0.0.1` (the host loopback interface), which is always permitted, fastest, and immune to bridge routing drops.

### Principle 2: Headless ngrok Operation
- **Concept**: By default, ngrok launches a local web inspection dashboard on port 4040. If multiple ngrok tunnels or another local tool already occupies port 4040, the container crashes on startup with an address conflict.
- **Solution**: Explicitly disabling the local web dashboard (`web_addr: false`) allows ngrok to run purely as a background network tunnel without claiming any local inspection ports.

### Principle 3: Direct API Deployments Over Heavy CLI Tools
- **Concept**: Using external CLI tools (like `netlify-cli`) inside build pipelines often introduces strict runtime requirements (e.g., demanding newer Node.js versions than what is available on older corporate Linux servers).
- **Solution**: Packaging the built frontend directory into a standard zip archive and publishing it directly to the provider's REST API using standard platform tools (such as Python) ensures 100% portability across any Linux server.

### Principle 4: Strict Separation of Code vs. State
- **Concept**: Everything required to compile and orchestrate the application is version-controlled in Git. Everything containing secret keys or database credentials lives exclusively in environment configuration on the target server.
- **Solution**: Even if the Git repository is made public, zero corporate credentials or internal IP addresses can be compromised.
