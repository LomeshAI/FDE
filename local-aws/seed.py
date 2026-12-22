"""Create the standard local AWS resources. Safe to run more than once.

Works against moto (start.ps1) or LocalStack (docker-compose.yml): both listen
on http://localhost:4566 by default. Override with AWS_ENDPOINT_URL.
"""

import json
import os

import boto3
from botocore.exceptions import ClientError

ENDPOINT = os.environ.get("AWS_ENDPOINT_URL", "http://localhost:4566")
REGION = os.environ.get("AWS_DEFAULT_REGION", "us-east-1")

BUCKET = "fde-local-artifacts"
TABLE = "fde-local-items"
QUEUE = "fde-local-jobs"
SECRET = "fde/local/app"


def client(service):
    return boto3.client(
        service,
        endpoint_url=ENDPOINT,
        region_name=REGION,
        aws_access_key_id="test",
        aws_secret_access_key="test",
    )


def seed():
    s3 = client("s3")
    if BUCKET in {b["Name"] for b in s3.list_buckets().get("Buckets", [])}:
        print(f"exists   s3 bucket        {BUCKET}")
    else:
        s3.create_bucket(Bucket=BUCKET)
        print(f"created  s3 bucket        {BUCKET}")

    ddb = client("dynamodb")
    try:
        ddb.create_table(
            TableName=TABLE,
            KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"},
                       {"AttributeName": "sk", "KeyType": "RANGE"}],
            AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"},
                                  {"AttributeName": "sk", "AttributeType": "S"}],
            BillingMode="PAY_PER_REQUEST",
        )
        print(f"created  dynamodb table   {TABLE}")
    except ClientError as e:
        if e.response["Error"]["Code"] != "ResourceInUseException":
            raise
        print(f"exists   dynamodb table   {TABLE}")

    url = client("sqs").create_queue(QueueName=QUEUE)["QueueUrl"]  # idempotent
    print(f"ready    sqs queue        {url}")

    sm = client("secretsmanager")
    try:
        sm.create_secret(Name=SECRET, SecretString=json.dumps({"api_key": "local-dev-only"}))
        print(f"created  secret           {SECRET}")
    except ClientError as e:
        if e.response["Error"]["Code"] != "ResourceExistsException":
            raise
        print(f"exists   secret           {SECRET}")


if __name__ == "__main__":
    seed()
