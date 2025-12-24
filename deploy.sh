#!/bin/bash

# =============================================================================
# AWS Lambda デプロイスクリプト
# =============================================================================

set -e

# 色定義
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}Game Recommend API - AWS Lambda Deploy${NC}"
echo -e "${GREEN}========================================${NC}"

# 環境変数チェック
if [ -z "$OPENAI_API_KEY" ]; then
    echo -e "${RED}Error: OPENAI_API_KEY is not set${NC}"
    echo "Please set: export OPENAI_API_KEY=sk-xxxxx"
    exit 1
fi

if [ -z "$SERPER_API_KEY" ]; then
    echo -e "${RED}Error: SERPER_API_KEY is not set${NC}"
    echo "Please set: export SERPER_API_KEY=xxxxx"
    exit 1
fi

# S3バケット名（SAMデプロイ用）
S3_BUCKET="${S3_BUCKET:-game-recommend-deploy-bucket}"
STACK_NAME="${STACK_NAME:-game-recommend-api}"
REGION="${AWS_REGION:-ap-northeast-1}"

echo -e "${YELLOW}Configuration:${NC}"
echo "  S3 Bucket: $S3_BUCKET"
echo "  Stack Name: $STACK_NAME"
echo "  Region: $REGION"
echo ""

# 依存パッケージをインストール
echo -e "${YELLOW}Installing dependencies...${NC}"
pip install -r requirements.txt -t ./package --upgrade --quiet

# パッケージをコピー
echo -e "${YELLOW}Preparing deployment package...${NC}"
cp -r app ./package/
cp -r *.py ./package/ 2>/dev/null || true

# SAM ビルド
echo -e "${YELLOW}Building with SAM...${NC}"
sam build --use-container

# SAM デプロイ
echo -e "${YELLOW}Deploying to AWS Lambda...${NC}"
sam deploy \
    --stack-name "$STACK_NAME" \
    --s3-bucket "$S3_BUCKET" \
    --region "$REGION" \
    --capabilities CAPABILITY_IAM \
    --parameter-overrides \
        "OpenAIApiKey=$OPENAI_API_KEY" \
        "SerperApiKey=$SERPER_API_KEY" \
        "SteamApiKey=${STEAM_API_KEY:-}" \
    --no-confirm-changeset \
    --no-fail-on-empty-changeset

# 出力を取得
echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}Deployment Complete!${NC}"
echo -e "${GREEN}========================================${NC}"

aws cloudformation describe-stacks \
    --stack-name "$STACK_NAME" \
    --region "$REGION" \
    --query 'Stacks[0].Outputs' \
    --output table

# クリーンアップ
rm -rf ./package
