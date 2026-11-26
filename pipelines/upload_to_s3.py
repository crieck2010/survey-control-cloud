"""Upload Phase 2 ingest outputs to S3 and verify with head-object.

Ready to run, but NOT run during the Phase 2 build: the build
environment had no AWS credentials. Requires boto3 and credentials
for an account allowed to create/use the target bucket.

Usage:
    python pipelines/upload_to_s3.py \
        [--bucket survey-control-cloud-data] \
        [--out data/ingest/portsmouth_bh4zz5gq]
"""

from __future__ import annotations

import argparse
from pathlib import Path

KEY_PREFIX = "nbs/portsmouth/BH4ZZ5GQ"
FILES = ("elevations_full.csv", "manifest.json")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bucket", default="survey-control-cloud-data")
    parser.add_argument(
        "--out", default="data/ingest/portsmouth_bh4zz5gq",
        help="Ingest output directory",
    )
    args = parser.parse_args(argv)

    try:
        import boto3
        from botocore.exceptions import NoCredentialsError
    except ImportError:
        print("boto3 is not installed; use the aws CLI commands in "
              "pipelines/README.md instead.")
        return 2

    out_dir = Path(args.out)
    s3 = boto3.client("s3")
    try:
        s3.head_bucket(Bucket=args.bucket)
    except Exception:
        s3.create_bucket(Bucket=args.bucket)
    for name in FILES:
        local = out_dir / name
        key = f"{KEY_PREFIX}/{name}"
        s3.upload_file(str(local), args.bucket, key)
        head = s3.head_object(Bucket=args.bucket, Key=key)
        print(f"uploaded s3://{args.bucket}/{key} "
              f"({head['ContentLength']} bytes, verified by head-object)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
