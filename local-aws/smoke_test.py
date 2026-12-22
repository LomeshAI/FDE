"""Round-trip each seeded service once. Exit code 0 means local AWS is working."""

import json
import sys
import uuid

from seed import BUCKET, ENDPOINT, QUEUE, SECRET, TABLE, client


def main():
    key = f"smoke/{uuid.uuid4()}.txt"
    s3 = client("s3")
    s3.put_object(Bucket=BUCKET, Key=key, Body=b"hello")
    assert s3.get_object(Bucket=BUCKET, Key=key)["Body"].read() == b"hello"
    s3.delete_object(Bucket=BUCKET, Key=key)
    print("ok  s3")

    ddb = client("dynamodb")
    item = {"pk": {"S": "smoke"}, "sk": {"S": key}}
    ddb.put_item(TableName=TABLE, Item=item)
    assert ddb.get_item(TableName=TABLE, Key=item)["Item"] == item
    ddb.delete_item(TableName=TABLE, Key=item)
    print("ok  dynamodb")

    sqs = client("sqs")
    url = sqs.get_queue_url(QueueName=QUEUE)["QueueUrl"]
    sqs.send_message(QueueUrl=url, MessageBody=key)
    msgs = sqs.receive_message(QueueUrl=url, WaitTimeSeconds=1).get("Messages", [])
    assert msgs and msgs[0]["Body"] == key
    sqs.delete_message(QueueUrl=url, ReceiptHandle=msgs[0]["ReceiptHandle"])
    print("ok  sqs")

    secret = client("secretsmanager").get_secret_value(SecretId=SECRET)["SecretString"]
    assert "api_key" in json.loads(secret)
    print("ok  secretsmanager")

    print(f"local AWS at {ENDPOINT} is working")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001 - report any failure as a non-zero exit
        print(f"FAIL: {e!r}", file=sys.stderr)
        sys.exit(1)
