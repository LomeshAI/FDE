# Local AWS

An AWS emulator on `http://localhost:4566` for development and tests. No real AWS account or credentials are used.

It runs on [moto](https://github.com/getmoto/moto) in server mode, which needs only Python. A LocalStack `docker-compose.yml` on the same port is included for when Docker Desktop (WSL 2) is installed.

## Use

```powershell
.\local-aws\start.ps1        # start moto, create resources (re-runnable)
.\local-aws\.venv\Scripts\python.exe .\local-aws\smoke_test.py   # verify
.\local-aws\stop.ps1         # stop (state is in memory and is lost)
```

The browser dashboard is at http://localhost:4566/moto-api/.

## Resources created by `seed.py`

| Service | Name |
|---|---|
| S3 bucket | `fde-local-artifacts` |
| DynamoDB table (`pk`, `sk` strings) | `fde-local-items` |
| SQS queue | `fde-local-jobs` |
| Secrets Manager secret | `fde/local/app` |

## Connect your code

Load `aws-local.env`, or set these variables:

```
AWS_ENDPOINT_URL=http://localhost:4566
AWS_DEFAULT_REGION=us-east-1
AWS_ACCESS_KEY_ID=test
AWS_SECRET_ACCESS_KEY=test
```

boto3 1.28+ and AWS CLI v2 use `AWS_ENDPOINT_URL` automatically, so `boto3.client("s3")` works with no code changes. Moto emulates nearly every AWS service, not just the four above; add the ones you need to `seed.py`.

## LocalStack (optional, needs Docker)

```powershell
docker compose -f local-aws/docker-compose.yml up -d --wait
.\local-aws\.venv\Scripts\python.exe .\local-aws\seed.py
```

Stop moto first because both use port 4566. LocalStack data is kept in `local-aws/volume/`.
