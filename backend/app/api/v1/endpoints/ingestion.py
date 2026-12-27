"""Versioned upload batch and ingestion status endpoints."""

from email import policy
from email.parser import BytesParser
from typing import Annotated, cast

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import TypeAdapter, ValidationError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db
from app.schemas.ingestion import (
    BatchUploadResponse,
    IngestionBatchPage,
    SourceType,
)
from app.services.ingestion.batch_service import (
    UploadedCSV,
    get_batch_response,
    list_upload_batches,
    process_upload_batch,
    retry_source_file,
)

router = APIRouter(prefix="/ingestion", tags=["ingestion"])
SOURCE_TYPE_ADAPTER = TypeAdapter(SourceType)


async def _read_limited_body(request: Request, maximum_bytes: int) -> bytes:
    content_length = request.headers.get("content-length")
    if content_length is not None:
        try:
            if int(content_length) > maximum_bytes:
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail="Upload batch exceeds the configured size limit",
                )
        except ValueError as error:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid Content-Length header",
            ) from error

    chunks: list[bytes] = []
    received_bytes = 0
    async for chunk in request.stream():
        received_bytes += len(chunk)
        if received_bytes > maximum_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="Upload batch exceeds the configured size limit",
            )
        chunks.append(chunk)
    return b"".join(chunks)


def _parse_multipart(
    content_type: str,
    body: bytes,
) -> tuple[list[tuple[str, bytes, str]], list[str]]:
    if not content_type.lower().startswith("multipart/form-data"):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Expected multipart/form-data",
        )

    message = BytesParser(policy=policy.default).parsebytes(
        (
            f"MIME-Version: 1.0\r\nContent-Type: {content_type}\r\n\r\n"
        ).encode("ascii")
        + body
    )
    if not message.is_multipart():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Malformed multipart upload",
        )

    uploaded_files: list[tuple[str, bytes, str]] = []
    source_types: list[str] = []
    for part in message.iter_parts():
        if part.get_content_disposition() != "form-data":
            continue
        name = part.get_param("name", header="content-disposition")
        payload = part.get_payload(decode=True) or b""
        if name == "files":
            filename = part.get_filename()
            if not filename:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="Each files part must include a filename",
                )
            uploaded_files.append((filename, payload, part.get_content_type()))
        elif name == "source_type":
            try:
                source_types.append(payload.decode("utf-8").strip())
            except UnicodeDecodeError as error:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="Source type fields must be UTF-8",
                ) from error

    return uploaded_files, source_types


@router.post(
    "/batches",
    response_model=BatchUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload and validate a batch of quality CSV files",
)
async def upload_batch(
    request: Request,
    session: Session = Depends(get_db),
) -> BatchUploadResponse:
    settings = get_settings()
    body = await _read_limited_body(request, settings.MAX_UPLOAD_BATCH_BYTES)
    files, source_types = _parse_multipart(
        request.headers.get("content-type", ""),
        body,
    )

    if not files:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="At least one files field is required",
        )
    if len(files) > settings.MAX_UPLOAD_FILES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"A batch may contain at most {settings.MAX_UPLOAD_FILES} files",
        )
    if len(source_types) != len(files):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Provide exactly one source_type field for each file",
        )

    uploads: list[UploadedCSV] = []
    for (filename, content, content_type), source_type in zip(
        files,
        source_types,
        strict=True,
    ):
        try:
            validated_source_type = SOURCE_TYPE_ADAPTER.validate_python(source_type)
        except ValidationError as error:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Unsupported source type: {source_type}",
            ) from error
        if len(filename) > 255:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Filenames must not exceed 255 characters",
            )
        uploads.append(
            UploadedCSV(
                original_filename=filename,
                source_type=cast(SourceType, validated_source_type),
                content=content,
                content_type=content_type,
            )
        )

    try:
        return process_upload_batch(session, uploads)
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(error),
        ) from error


@router.get(
    "/batches",
    response_model=IngestionBatchPage,
    summary="List recent ingestion batches",
)
def read_batches(
    session: Annotated[Session, Depends(get_db)],
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
) -> IngestionBatchPage:
    total, items = list_upload_batches(session, offset=offset, limit=limit)
    return IngestionBatchPage(
        total=total,
        offset=offset,
        limit=limit,
        items=items,
    )


@router.get(
    "/batches/{batch_reference}",
    response_model=BatchUploadResponse,
    summary="Retrieve ingestion status for an upload batch",
)
def read_batch(
    batch_reference: str,
    session: Session = Depends(get_db),
) -> BatchUploadResponse:
    response = get_batch_response(session, batch_reference)
    if response is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Upload batch not found",
        )
    return response


@router.post(
    "/files/{source_file_id}/retry",
    response_model=BatchUploadResponse,
    summary="Retry processing a failed or partially failed source file",
)
def retry_file(
    source_file_id: int,
    session: Session = Depends(get_db),
) -> BatchUploadResponse:
    try:
        response = retry_source_file(session, source_file_id)
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error
    except FileNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error
    if response is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Source file not found",
        )
    return response
