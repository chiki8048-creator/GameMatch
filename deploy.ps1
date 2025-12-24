# =============================================================================
# AWS Lambda デプロイスクリプト (PowerShell版)
# =============================================================================

$ErrorActionPreference = "Stop"

Write-Host "========================================" -ForegroundColor Green
Write-Host "Game Recommend API - AWS Lambda Deploy" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green

# 環境変数チェック
if (-not $env:OPENAI_API_KEY) {
    Write-Host "Error: OPENAI_API_KEY is not set" -ForegroundColor Red
    Write-Host 'Please set: $env:OPENAI_API_KEY = "sk-xxxxx"'
    exit 1
}

if (-not $env:SERPER_API_KEY) {
    Write-Host "Error: SERPER_API_KEY is not set" -ForegroundColor Red
    Write-Host 'Please set: $env:SERPER_API_KEY = "xxxxx"'
    exit 1
}

# 設定
$S3_BUCKET = if ($env:S3_BUCKET) { $env:S3_BUCKET } else { "game-recommend-deploy-bucket" }
$STACK_NAME = if ($env:STACK_NAME) { $env:STACK_NAME } else { "game-recommend-api" }
$REGION = if ($env:AWS_REGION) { $env:AWS_REGION } else { "ap-northeast-1" }

Write-Host "Configuration:" -ForegroundColor Yellow
Write-Host "  S3 Bucket: $S3_BUCKET"
Write-Host "  Stack Name: $STACK_NAME"
Write-Host "  Region: $REGION"
Write-Host ""

# 依存パッケージをインストール
Write-Host "Installing dependencies..." -ForegroundColor Yellow
pip install -r requirements.txt -t ./package --upgrade --quiet

# パッケージをコピー
Write-Host "Preparing deployment package..." -ForegroundColor Yellow
Copy-Item -Path "app" -Destination "./package/" -Recurse -Force
Copy-Item -Path "*.py" -Destination "./package/" -Force -ErrorAction SilentlyContinue

# SAM ビルド
Write-Host "Building with SAM..." -ForegroundColor Yellow
sam build --use-container

# SAM デプロイ
Write-Host "Deploying to AWS Lambda..." -ForegroundColor Yellow
$STEAM_API_KEY = if ($env:STEAM_API_KEY) { $env:STEAM_API_KEY } else { "" }

sam deploy `
    --stack-name $STACK_NAME `
    --s3-bucket $S3_BUCKET `
    --region $REGION `
    --capabilities CAPABILITY_IAM `
    --parameter-overrides `
        "OpenAIApiKey=$env:OPENAI_API_KEY" `
        "SerperApiKey=$env:SERPER_API_KEY" `
        "SteamApiKey=$STEAM_API_KEY" `
    --no-confirm-changeset `
    --no-fail-on-empty-changeset

# 出力を取得
Write-Host "========================================" -ForegroundColor Green
Write-Host "Deployment Complete!" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green

aws cloudformation describe-stacks `
    --stack-name $STACK_NAME `
    --region $REGION `
    --query 'Stacks[0].Outputs' `
    --output table

# クリーンアップ
Remove-Item -Path "./package" -Recurse -Force -ErrorAction SilentlyContinue
