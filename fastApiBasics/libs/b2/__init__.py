import logging
from functools import lru_cache

import b2sdk.v2 as b2

from fastApiBasics.config import config

logger = logging.getLogger(__name__)


@lru_cache
def b2_api():
    logger.debug("Initializing B2 API")
    info = b2.InMemoryAccounInfo()
    b2_api = b2.B2Api(info)
    b2_api.authorize_account("production", config.B2_KEY_ID, config.B2_APPLICATION_KEY)
    return b2_api


@lru_cache
def b2_get_bucket(api: b2.B2Api):
    return api.get_bucket_by_name(config.B2_BUCKET_NAME)


def b2_upload_file(file_path: str, file_name: str):
    api = b2_api()

    logger.debug("Uploading file to B2: %s as %s", file_path, file_name)
    uploaded_file = b2_get_bucket(api).upload_local_file(local_file=file_path, file_name=file_name)

    download_url = api.get_download_url_for_file_by_id(uploaded_file.id_)
    logger.info("File uploaded to B2: %s", download_url)
    return download_url
