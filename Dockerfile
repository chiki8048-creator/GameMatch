FROM --platform=linux/amd64 public.ecr.aws/lambda/python:3.11

# ビルドツールをインストール（tiktoken に必要）
RUN yum install -y gcc rust cargo && yum clean all

# 依存関係をコピーしてインストール
COPY requirements.txt ${LAMBDA_TASK_ROOT}/
RUN pip install --no-cache-dir -r requirements.txt

# アプリケーションコードをコピー
COPY app/ ${LAMBDA_TASK_ROOT}/app/

# Lambda ハンドラーを設定
CMD ["app.api.main.handler"]
