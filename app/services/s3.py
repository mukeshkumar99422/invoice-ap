import boto3

from ..config import settings

_s3 = boto3.client("s3", region_name=settings.aws_region)


def upload_bytes(key: str, data: bytes, content_type: str) -> None:
    _s3.put_object(Bucket=settings.s3_bucket, Key=key, Body=data, ContentType=content_type)


def download_bytes(key: str) -> bytes:
    return _s3.get_object(Bucket=settings.s3_bucket, Key=key)["Body"].read()


def presign(key: str | None, expires: int = 900) -> str | None:
    if not key:
        return None
    return _s3.generate_presigned_url(
        "get_object", Params={"Bucket": settings.s3_bucket, "Key": key}, ExpiresIn=expires
    )


def delete_prefix(prefix: str | None) -> None:
    if not prefix:
        return
    paginator = _s3.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=settings.s3_bucket, Prefix=prefix):
        objs = [{"Key": o["Key"]} for o in page.get("Contents", [])]
        if objs:
            _s3.delete_objects(Bucket=settings.s3_bucket, Delete={"Objects": objs})
