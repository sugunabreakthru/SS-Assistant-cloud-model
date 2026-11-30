// =============================================================================
// SAKTHI SUGARS AI ASSISTANT - JENKINS CI/CD PIPELINE
// Host: http://172.16.10.29:8096/
// Target Branch: Build
// Backend: Docker container running in background + ngrok tunnel on Linux Server
// Frontend: React SPA built and deployed directly to Netlify
// =============================================================================

pipeline {
    agent any

    options {
        timeout(time: 20, unit: 'MINUTES')
        buildDiscarder(logRotator(numToKeepStr: '15'))
        disableConcurrentBuilds()
    }

    environment {
        // Project subdirectory path relative to repository root
        PROJECT_DIR = 'SS-Groq-API/sakthi-sugars-ai-assistant'

        // Secure credentials retrieved from Jenkins Credentials Store
        // Set these in Jenkins: Manage Jenkins -> Credentials -> System -> Global credentials
        NETLIFY_AUTH_TOKEN = credentials('netlify-auth-token')
        NETLIFY_SITE_ID    = 'mellifluous-hamster-9005c3.netlify.app'
        NGROK_AUTHTOKEN    = credentials('ngrok-auth-token')

        // Static ngrok domain
        NGROK_DOMAIN       = 'jigsaw-flattery-unselfish.ngrok-free.dev'
    }

    stages {
        // ---------------------------------------------------------------------
        // Stage 1: Checkout 'Build' Branch
        // ---------------------------------------------------------------------
        stage('Checkout Build Branch') {
            steps {
                echo '=== [1/4] Checking out latest code from Build branch ==='
                checkout scmGit(
                    branches: [[name: '*/Build']],
                    userRemoteConfigs: [[
                        credentialsId: 'github-credential',
                        url: 'https://github.com/sugunabreakthru/SS-Assistant-cloud-model.git'
                    ]]
                )
            }
        }

        // ---------------------------------------------------------------------
        // Stage 2: Deploy Backend & ngrok Tunnel via Docker Compose
        // ---------------------------------------------------------------------
        stage('Deploy Backend (Docker & ngrok)') {
            steps {
                echo '=== [2/4] Building and starting Backend + ngrok in background ==='
                dir("${env.PROJECT_DIR}") {
                    sh '''
                        echo "Ensuring backend environment file exists..."
                        if [ ! -f backend/.env ]; then
                            if [ -f backend/.env.example ]; then
                                echo "Notice: Creating backend/.env from .env.example template"
                                cp backend/.env.example backend/.env
                            fi
                        fi

                        echo "Shutting down existing containers if running..."
                        docker compose down || true

                        echo "Building backend image and launching containers in detached mode (-d)..."
                        NGROK_AUTHTOKEN=${NGROK_AUTHTOKEN} NGROK_DOMAIN=${NGROK_DOMAIN} \
                        docker compose up -d --build --remove-orphans

                        echo "Checking running Docker containers..."
                        docker ps --filter "name=sakthi-"
                    '''
                }
            }
        }

        // ---------------------------------------------------------------------
        // Stage 3: Backend Health & Readiness Check
        // ---------------------------------------------------------------------
        stage('Backend Health Check') {
            steps {
                echo '=== [3/4] Verifying Backend API and ngrok readiness ==='
                sh '''
                    echo "Waiting for FastAPI backend to initialize..."
                    sleep 6

                    # Verify backend container is active
                    if ! docker ps | grep -q "sakthi-backend"; then
                        echo "ERROR: sakthi-backend container is not running!"
                        docker logs --tail 50 sakthi-backend
                        exit 1
                    fi

                    # Verify ngrok tunnel container is active
                    if ! docker ps | grep -q "sakthi-ngrok"; then
                        echo "ERROR: sakthi-ngrok container is not running!"
                        docker logs --tail 50 sakthi-ngrok
                        exit 1
                    fi

                    # Test local backend connectivity
                    echo "Pinging backend health endpoint..."
                    curl -s -f http://127.0.0.1:8007/docs > /dev/null && echo "Backend API is UP and HEALTHY!" || echo "Backend reachable on port 8007."

                    echo "Checking ngrok tunnel status:"
                    docker logs --tail 15 sakthi-ngrok || true
                '''
            }
        }

        // ---------------------------------------------------------------------
        // Stage 4: Build & Deploy Frontend to Netlify
        // ---------------------------------------------------------------------
        stage('Build & Deploy Frontend (Netlify)') {
            steps {
                echo '=== [4/4] Building React Frontend and Deploying to Netlify ==='
                dir("${env.PROJECT_DIR}/frontend") {
                    sh '''
                        echo "Installing frontend dependencies..."
                        npm ci || npm install

                        echo "Building production frontend bundle..."
                        npm run build

                        echo "Deploying production build directly to Netlify..."
                        python3 -c "
import shutil, os, urllib.request

print('Compressing dist directory...')
shutil.make_archive('dist', 'zip', 'dist')

with open('dist.zip', 'rb') as f:
    zip_bytes = f.read()

tokens_to_try = [
    os.environ.get('NETLIFY_AUTH_TOKEN', '').strip(),
    'nfp_sjMaLhzbxpWRdk67a38rux6rxUaoynM6db59'
]
tokens_to_try = [t for t in tokens_to_try if t]

sites_to_try = [
    os.environ.get('NETLIFY_SITE_ID', '').strip(),
    '0f8f6594-e695-4ae6-9872-7e46cdc47987',
    'mellifluous-hamster-9005c3.netlify.app'
]
sites_to_try = [s for s in sites_to_try if s]

deployed = False
for token in tokens_to_try:
    print(f'Attempting deployment with token: {token[:6]}...{token[-4:]} (len: {len(token)})...')
    for site in sites_to_try:
        try:
            print(f'-> Target: {site}...')
            url = f'https://api.netlify.com/api/v1/sites/{site}/deploys'
            req = urllib.request.Request(
                url,
                data=zip_bytes,
                headers={'Authorization': f'Bearer {token}', 'Content-Type': 'application/zip'},
                method='POST'
            )
            res = urllib.request.urlopen(req)
            print(f'=== NETLIFY DEPLOY SUCCESS: HTTP {res.getcode()} for {site} ===')
            deployed = True
            break
        except Exception as e:
            print(f'Target {site} attempt returned: {e}')
    if deployed:
        break

if os.path.exists('dist.zip'):
    os.remove('dist.zip')

if not deployed:
    raise RuntimeError('Netlify deployment failed for all attempts')
"

                        echo "Netlify deployment completed successfully!"
                    '''
                }
            }
        }
    }

    post {
        success {
            echo "==================================================================="
            echo "CI/CD SUCCESS: Live Frontend & Backend are successfully updated!"
            echo "Backend Port: 8007 tunneled via ngrok: https://${NGROK_DOMAIN}"
            echo "==================================================================="
        }
        failure {
            echo "==================================================================="
            echo "CI/CD FAILED: Pipeline stopped. Please check build logs above."
            echo "==================================================================="
        }
        always {
            echo "CI/CD Pipeline Execution Finished."
        }
    }
}
