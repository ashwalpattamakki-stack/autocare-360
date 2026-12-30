"""Private file storage in S3."""

from fastapi import HTTPException, Response, UploadFile

from . import aws, config

MAX_BYTES = 4 * 1024 * 1024  # Lambda accepts about 4.5 MB per request
# Checked against the content itself, because names and headers can lie.
_SIGNATURES = {
    b"%PDF-": ("application/pdf", "pdf"),
    b"\x89PNG\r\n\x1a\n": ("image/png", "png"),
    b"\xff\xd8\xff": ("image/jpeg", "jpg"),
}


def save_upload(upload: UploadFile, prefix: str) -> str:
    content = upload.file.read(MAX_BYTES + 1)
    if len(content) > MAX_BYTES:
        raise HTTPException(413, "The file is larger than 4 MB")
    for signature, (media_type, extension) in _SIGNATURES.items():
        if content.startswith(signature):
            key = f"{prefix}.{extension}"
            save(key, content, media_type)
            return key
    raise HTTPException(415, "Upload a PDF, PNG or JPEG file")


def save(key: str, content: bytes, media_type: str) -> None:
    aws.s3.put_object(Bucket=config.S3_BUCKET, Key=key, Body=content, ContentType=media_type)


def delete(key: str | None) -> None:
    if key:
        aws.s3.delete_object(Bucket=config.S3_BUCKET, Key=key)


def download(key: str | None) -> Response:
    if not key:
        raise HTTPException(404, "No file has been added")
    stored = aws.s3.get_object(Bucket=config.S3_BUCKET, Key=key)
    return Response(stored["Body"].read(), media_type=stored["ContentType"])
