#!/bin/bash
# Docker Lambda デプロイスクリプト

set -e

# 設定
REGION="ap-northeast-1"
REPO_NAME="game-recommend-api"
FUNCTION_NAME="game-recommend-api"

# AWS アカウント ID を取得
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
ECR_URI="${ACCOUNT_ID}.dkr.ecr.${REGION}.amazonaws.com/${REPO_NAME}"

echo "=== Docker Lambda Deploy ==="
echo "Account: ${ACCOUNT_ID}"
echo "ECR URI: ${ECR_URI}"

# ECR にログイン
echo "1. ECR にログイン中..."
aws ecr get-login-password --region ${REGION} | docker login --username AWS --password-stdin ${ACCOUNT_ID}.dkr.ecr.${REGION}.amazonaws.com

# Docker イメージをビルド
echo "2. Docker イメージをビルド中..."
docker build -t ${REPO_NAME}:latest .

# タグ付け
echo "3. イメージにタグ付け中..."
docker tag ${REPO_NAME}:latest ${ECR_URI}:latest

# ECR にプッシュ
echo "4. ECR にプッシュ中..."
docker push ${ECR_URI}:latest

# Lambda を更新
echo "5. Lambda を更新中..."
aws lambda update-function-code \
    --function-name ${FUNCTION_NAME} \
    --image-uri ${ECR_URI}:latest \
    --region ${REGION}

echo "=== デプロイ完了! ==="
