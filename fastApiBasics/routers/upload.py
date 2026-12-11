import logging
import tempfile

import aiofiles
from fastapi import APIRouter, HTTPException, UploadFile, status

from fastApiBasics.libs.b2 import b2_upload_file

logger = logging.getLogger(__name__)

router = APIRouter()

# client -} server(tempfile) -} B2 -} delete(tempfile)
# client split up file into chunks 1Mb
# client sends up chunks to the server one at a time
# client reassembles the chunks into the original file
# server temporarily stores the chunks in a tempfile
# server uploads the reassembled file to B2
# server deletes the tempfile after successful upload

CHUNK_SIZE = 1024 * 1024  # 1Mb


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_file(file: UploadFile):
    try:
        with tempfile.NamedTemporaryFile(delete=False) as temp_file:
            filename = temp_file.name
            logger.info(f"Temporary file created: {filename}")
            async with aiofiles.open(filename, "wb") as out_file:
                while chunk := await file.read(CHUNK_SIZE):
                    await out_file.write(chunk)
            file_url = b2_upload_file(local_filename=filename, file_name=file.filename)
    except Exception as e:  # noqa: BLE001
        logger.error(f"Error uploading file: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))
    finally:
        try:
            import os

            os.remove(filename)
            logger.info(f"Temporary file deleted: {filename}")
        except Exception as e:  # noqa: BLE001
            logger.error(f"Error deleting temporary file: {e}")
    return {"detail": f"Successfully uploaded {file.filename}", "file_url": file_url}
