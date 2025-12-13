# AWS Deployment Guide: SkyOps Agent + Streamlit UI

## Overview
Deploy **skyops_agent.py** (AWS operations backend) with **SkyOps_Assistant.py** (Streamlit UI) to AWS App Runner for a fully managed, serverless deployment.

---

## Step 1: Prepare Your Deployment Artifacts

### 1.1 Create/Update `.dockerignore` File
Create `.dockerignore` in your project root to exclude unnecessary files:

```
.git
.gitignore
__pycache__
*.pyc
.pytest_cache
.venv
venv/
*.egg-info
.vscode
.idea
*.log
.DS_Store
backup/
agents/
terraform.tfstate*
```

### 1.2 Verify Dockerfile
Ensure your `Dockerfile` exists and is configured correctly:

```dockerfile
# Dockerfile
FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# App Runner sets PORT (default 8080). Streamlit must listen on 0.0.0.0 and that port.
ENV PORT=8080
EXPOSE 8080

# Run Streamlit UI with skyops_agent backend
CMD streamlit run my_agent/SkyOps_Assistant.py \
    --server.port $PORT \
    --server.address 0.0.0.0 \
    --server.enableCORS false
```

### 1.3 Update `requirements.txt`
Ensure all dependencies are listed:

```
strands-agents>=1.0.0
strands-agents-tools>=0.2.0
streamlit>=1.50.0
boto3>=1.26.0
```

### 1.4 Create `.env.example` File
For reference (do NOT commit `.env` with secrets):

```
AWS_DEFAULT_REGION=us-east-1
AWS_ACCOUNT_ID=<your-account-id>
```

---

## Step 2: Push Code to GitHub

### 2.1 Initialize Git Repository (if not already done)
```powershell
cd c:\Users\amimonda\SkyOps\01-learning
git init
git add .
git commit -m "Initial commit: SkyOps Agent with Streamlit UI"
```

### 2.2 Create GitHub Repository
1. Go to https://github.com/new
2. Create a new repo named `skyops-agent`
3. Push your code:

```powershell
git remote add origin https://github.com/<YOUR-USERNAME>/skyops-agent.git
git branch -M main
git push -u origin main
```

---

## Step 3: Set Up AWS App Runner

### 3.1 Prerequisites
- AWS Account with App Runner permissions
- GitHub personal access token (Settings > Developer Settings > Personal Access Tokens > Generate New Token)
  - Scopes needed: `repo`, `admin:repo_hook`

### 3.2 Create App Runner Service (Console)

1. **Open AWS App Runner Console**
   - Go to: https://console.aws.amazon.com/apprunner/

2. **Click "Create an App Runner service"**

3. **Configure Source**
   - Source: `GitHub`
   - Click "Connect to GitHub"
   - Authorize AWS App Runner to access your GitHub account
   - Select repository: `skyops-agent`
   - Branch: `main`
   - Deployment trigger: `Automatic` (redeploy on push)

4. **Configure Build**
   - Build type: `Dockerfile`
   - Dockerfile path: `Dockerfile` (default)

5. **Configure Service**
   - Service name: `skyops-agent`
   - Port: `8080` (Streamlit default)
   - vCPU: `1`
   - Memory: `2 GB`
   - Environment variables:
     ```
     AWS_DEFAULT_REGION=us-east-1
     ```

6. **Configure IAM Role**
   - Create new service role named: `AppRunnerSkyOpsRole`
   - **Required permissions** (add inline policy):
     ```json
     {
       "Version": "2012-10-17",
       "Statement": [
         {
           "Effect": "Allow",
           "Action": [
             "ec2:*",
             "s3:*",
             "cloudwatch:*",
             "logs:*",
             "rds:*",
             "elasticache:*",
             "lambda:*"
           ],
           "Resource": "*"
         }
       ]
     }
     ```

7. **Review and Create**
   - Review settings
   - Click "Create & Deploy"
   - Wait 3-5 minutes for deployment

### 3.3 Verify Deployment
1. Go to App Runner service details
2. Copy the **Public Domain URL** (e.g., `https://abc123.us-east-1.apprunner.amazonaws.com`)
3. Open URL in browser to test Streamlit UI
4. Test with a simple AWS command like: `"List my EC2 instances"`

---

## Step 4: Configure Proper IAM Access (Recommended)

### 4.1 Create Dedicated IAM User
For better security, create an App Runner user instead of using root credentials:

```powershell
# Using AWS CLI
aws iam create-user --user-name skyops-apprunner-user

aws iam attach-user-policy `
  --user-name skyops-apprunner-user `
  --policy-arn arn:aws:iam::aws:policy/PowerUserAccess

# Create access key
aws iam create-access-key --user-name skyops-apprunner-user
```

### 4.2 Pass IAM Credentials to App Runner (Optional)
If using IAM user credentials instead of role:

1. In App Runner service settings > Environment variables:
   ```
   AWS_ACCESS_KEY_ID=<your-key-id>
   AWS_SECRET_ACCESS_KEY=<your-secret-key>
   AWS_DEFAULT_REGION=us-east-1
   ```

2. **Note**: Using instance roles (Step 3.6) is preferred for security.

---

## Step 5: Monitor & Troubleshoot

### 5.1 View Logs
```powershell
# In AWS Console:
# App Runner Service > Logs
# View real-time logs for deployment and runtime issues
```

### 5.2 Common Issues & Solutions

| Issue | Solution |
|-------|----------|
| Port binding error | Ensure `EXPOSE 8080` in Dockerfile and `--server.port $PORT` in CMD |
| Streamlit won't load | Add `--server.enableCORS false` to startup command |
| AWS API calls fail | Verify IAM role has required permissions (EC2, S3, CloudWatch, etc.) |
| Build fails | Check requirements.txt for correct package versions |
| Agent not responding | Check App Runner logs; ensure strands-agents package is installed |

### 5.3 View Recent Deployment Logs
```powershell
# Using AWS CLI
aws apprunner describe-service `
  --service-arn arn:aws:apprunner:us-east-1:<account-id>:service/skyops-agent/

# View logs
aws logs tail /aws/apprunner/skyops-agent --follow
```

---

## Step 6: Update Deployment (After Code Changes)

### 6.1 For Automatic Updates
Simply push to main branch:
```powershell
git add .
git commit -m "Update agent logic"
git push origin main
# App Runner automatically redeploys in 3-5 minutes
```

### 6.2 Manual Redeploy
1. Go to App Runner service console
2. Click "Actions" > "Start deployment"
3. Wait for completion

---

## Step 7: Cost Optimization

### Pricing Breakdown (Approximate)
- **Compute**: $0.07/vCPU-hour + $0.015/GB-hour
  - For 1 vCPU, 2 GB: ~$50-60/month (always on)
  - For 0.25 vCPU, 0.5 GB: ~$12-15/month (lighter workload)

### Cost Reduction Tips
1. **Reduce instance size** for development:
   - Change to 0.25 vCPU, 0.5 GB in App Runner settings
2. **Use concurrency limits**:
   - Set max concurrent requests in Streamlit config
3. **Enable auto-scaling**:
   - App Runner > Auto Scaling > Configure min/max instances
4. **Stop when not in use** (for dev/test):
   - Right-click service > Pause

---

## Step 8: Production Best Practices

### 8.1 Add Secrets Management (AWS Secrets Manager)
If you add API keys in the future:

```powershell
# Store secret
aws secretsmanager create-secret `
  --name skyops/openai-api-key `
  --secret-string <your-api-key>

# App Runner automatically injects via environment variables
```

### 8.2 Add Custom Domain
1. App Runner service > Custom domains
2. Add your domain (requires DNS CNAME)
3. Request SSL certificate

### 8.3 Enable VPC Connectivity (Optional)
If agents need private AWS resources:
1. App Runner > Networking
2. Configure VPC with subnets
3. Ensure security groups allow outbound traffic

### 8.4 Enable CloudWatch Alarms
```powershell
# Monitor service health
aws cloudwatch put-metric-alarm `
  --alarm-name skyops-agent-errors `
  --alarm-description "Alert if agent service has errors" `
  --metric-name Errors `
  --namespace AWS/AppRunner `
  --statistic Sum `
  --period 300 `
  --threshold 5 `
  --comparison-operator GreaterThanThreshold
```

---

## Step 9: Rollback Strategy

### 9.1 Quick Rollback
If deployment has issues:
1. App Runner console > Service history
2. Select previous deployment
3. Click "Deploy"

### 9.2 Automated Rollback (Optional)
Use CodeDeploy for automatic rollback:
- Requires GitHub integration + CodeDeploy pipeline
- Recommended for production with high availability needs

---

## Deployment Checklist

- [ ] Dockerfile created and tested locally
- [ ] `requirements.txt` updated with all dependencies
- [ ] `.dockerignore` created to exclude unnecessary files
- [ ] Code pushed to GitHub main branch
- [ ] AWS App Runner service created
- [ ] IAM role attached with AWS permissions
- [ ] Environment variables configured (AWS_DEFAULT_REGION)
- [ ] Deployment successful (URL accessible)
- [ ] Streamlit UI loads without errors
- [ ] Agent responds to test commands
- [ ] Logs monitored for errors
- [ ] Cost monitoring enabled

---

## Testing Your Deployment

### Test Commands to Try in UI
```
"List all EC2 instances in us-east-1"
"Create a new security group named test-sg"
"Describe my S3 buckets"
"Get AWS account information"
```

### Expected Behavior
- UI loads at App Runner URL
- Text input accepts prompts
- Agent processes request and returns AWS data
- No authentication required (add later if needed)

---

## Support & Troubleshooting

- **Streamlit Docs**: https://docs.streamlit.io/
- **App Runner Docs**: https://docs.aws.amazon.com/apprunner/
- **Strands Agents Docs**: https://strandsagents.com/
- **AWS CLI Reference**: https://docs.aws.amazon.com/cli/

---

**Next Steps:**
1. Follow steps 1-3 to deploy
2. Test at the public URL
3. Share the URL with your team
4. Monitor logs daily for first week
5. Optimize instance size based on usage patterns
