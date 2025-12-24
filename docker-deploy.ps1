# Docker Lambda Deploy Script (PowerShell)
# Usage: .\docker-deploy.ps1

$ErrorActionPreference = "Stop"

# Configuration
$REGION = "ap-northeast-1"
$ACCOUNT_ID = "140570830572"
$REPO_NAME = "game-recommend-api"
$FUNCTION_NAME = "game-recommend-api"
$ECR_URI = "$ACCOUNT_ID.dkr.ecr.$REGION.amazonaws.com/$REPO_NAME"
$FUNCTION_URL = "https://6x6de6sftpakp6v3kr2gcwnoei0luhoe.lambda-url.ap-northeast-1.on.aws/"

# Use Legacy builder
$env:DOCKER_BUILDKIT = "0"

Write-Host "=== Docker Lambda Deploy ===" -ForegroundColor Cyan
Write-Host "ECR URI: $ECR_URI"
Write-Host ""

# Step 1: ECR Login
Write-Host "[1/4] ECR Login..." -ForegroundColor Yellow
aws ecr get-login-password --region $REGION | docker login --username AWS --password-stdin "$ACCOUNT_ID.dkr.ecr.$REGION.amazonaws.com"
if ($LASTEXITCODE -ne 0) {
    Write-Host "ECR Login Failed" -ForegroundColor Red
    exit 1
}
Write-Host "ECR Login Success" -ForegroundColor Green

# Step 2: Docker Build
Write-Host ""
Write-Host "[2/4] Building Docker Image..." -ForegroundColor Yellow
docker build -t "${REPO_NAME}:latest" .
if ($LASTEXITCODE -ne 0) {
    Write-Host "Docker Build Failed" -ForegroundColor Red
    exit 1
}
Write-Host "Docker Build Success" -ForegroundColor Green

# Step 3: Tag and Push
Write-Host ""
Write-Host "[3/4] Pushing to ECR..." -ForegroundColor Yellow
docker tag "${REPO_NAME}:latest" "${ECR_URI}:latest"
docker push "${ECR_URI}:latest"
if ($LASTEXITCODE -ne 0) {
    Write-Host "ECR Push Failed" -ForegroundColor Red
    exit 1
}
Write-Host "ECR Push Success" -ForegroundColor Green

# Step 4: Update Lambda
Write-Host ""
Write-Host "[4/4] Updating Lambda..." -ForegroundColor Yellow
aws lambda update-function-code --function-name $FUNCTION_NAME --image-uri "${ECR_URI}:latest" --region $REGION | Out-Null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Lambda Update Failed" -ForegroundColor Red
    exit 1
}
Write-Host "Lambda Update Success" -ForegroundColor Green

Write-Host ""
Write-Host "=== Deploy Complete! ===" -ForegroundColor Green
Write-Host "Function URL: $FUNCTION_URL"
