Log into your Linux server (via SSH or terminal).
Edit the .env file:

nano /path/to/SS-Groq-API/sakthi-sugars-ai-assistant/backend/.env

OPENROUTER_API_KEY=gsk_your_new_groq_api_key_here
docker restart sakthi-backend





Method B: Through Jenkins UI (Zero SSH Needed)

If you don't want developers logging into the Linux server via SSH, you can manage the .env file directly inside Jenkins:

Go to your Jenkins: http://172.16.10.29:8096/ ➔ Manage Jenkins ➔ Credentials.

Create a credential of type "Secret file" with ID backend-env-file and upload your .env.

In Jenkinsfile, add:

withCredentials([file(credentialsId: 'backend-env-file', variable: 'ENV_FILE')]) {
    sh 'cp $ENV_FILE SS-Groq-API/sakthi-sugars-ai-assistant/backend/.env'
}

Whenever an API key expires:
Simply upload the updated .env in Jenkins Credentials.
Click "Build Now".
Jenkins automatically copies the new keys and restarts the container!