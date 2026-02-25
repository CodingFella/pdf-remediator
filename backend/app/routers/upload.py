import io
import uuid
import aiofiles
from pathlib import Path
from fastapi import APIRouter, UploadFile, File, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from app.services.extractor import extract_landmarks
from app.services.renderer import get_page_info, render_page

router = APIRouter()

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

MAX_FILE_SIZE = 50 * 1024 * 1024  # 50 MB


def _validate_and_resolve(job_id: str) -> Path:
    """Validate job ID format and return the file path, or raise 400/404."""
    if not all(c.isalnum() or c == "-" for c in job_id):
        raise HTTPException(status_code=400, detail="Invalid job ID.")
    path = UPLOAD_DIR / f"{job_id}.pdf"
    if not path.exists():
        raise HTTPException(status_code=404, detail="File not found.")
    return path


@router.post("/upload")
async def upload_pdf(file: UploadFile = File(...)):
    if file.content_type != "application/pdf":
        raise HTTPException(status_code=400, detail="Only PDF files are accepted.")

    job_id = str(uuid.uuid4())
    dest = UPLOAD_DIR / f"{job_id}.pdf"

    size = 0
    async with aiofiles.open(dest, "wb") as out:
        while chunk := await file.read(1024 * 1024):  # 1 MB chunks
            size += len(chunk)
            if size > MAX_FILE_SIZE:
                await out.close()
                dest.unlink(missing_ok=True)
                raise HTTPException(status_code=413, detail="File exceeds 50 MB limit.")
            await out.write(chunk)

    return {
        "job_id": job_id,
        "filename": file.filename,
        "size_bytes": size,
        "message": "PDF received successfully.",
    }


@router.get("/file/{job_id}")
async def get_pdf(job_id: str):
    path = _validate_and_resolve(job_id)
    return FileResponse(path, media_type="application/pdf")


@router.get("/pages/{job_id}/info")
async def get_pages_info(job_id: str):
    path = _validate_and_resolve(job_id)
    return get_page_info(path)


@router.get("/pages/{job_id}/{page_num}")
async def get_page_image(job_id: str, page_num: int, dpi: int = 150):
    path = _validate_and_resolve(job_id)
    try:
        png_bytes = render_page(path, page_num - 1, dpi=min(dpi, 300))
    except ValueError:
        raise HTTPException(status_code=400, detail="Page number out of range.")
    return StreamingResponse(io.BytesIO(png_bytes), media_type="image/png")


@router.get("/landmarks/{job_id}")
async def get_landmarks(job_id: str):
    path = _validate_and_resolve(job_id)
    return extract_landmarks(path)

@router.on_event("startup")
def debug_startup():
    extract_landmarks("uploads/051b2570-ee7a-49db-9447-1a698e6a3b3f.pdf", "uploads/output.pdf")
