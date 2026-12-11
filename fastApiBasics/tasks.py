import logging
from json import JSONDecodeError

import httpx
from databases import Database

from fastApiBasics.config import config
from fastApiBasics.database import post_table

logger = logging.getLogger(__name__)


class APIResponseError(Exception):
    pass


async def send_simple_email(to: str, subject: str, body: str):
    logger.debug(f"Sending email to {to[:3]} with subject {subject[:20]}")
    async with httpx.AsyncClient() as client:
        try:
            response = await client.post(
                f"https://api.mailgun.net/v3/{config.MAILGUN_DOMAIN}/messages",
                auth=("api", config.MAILGUN_API_KEY),
                data={
                    "from": f"Mailgun Sandbox <postmaster@{config.MAILGUN_DOMAIN}>",
                    "to": [to],
                    "subject": subject,
                    "text": body,
                },
            )
            response.raise_for_status()
        except httpx.HTTPError as e:
            logger.error(f"Failed to send email: {e}")
            raise APIResponseError(
                f"Email API failed with status code {response.status_code}"
            ) from e


async def send_user_registration_email(email: str, confirmation_url: str):
    return await send_simple_email(
        email,
        "Succesfully signed up",
        (
            f"Hi {email}. Thank you for signing up!"
            "Please confirm your registration "
            f"by clicking the following link: {confirmation_url}"
        ),
    )


async def _generate_cute_creature_api(prompt: str):
    async with httpx.AsyncClient() as client:
        try:
            response = await client.post(
                "https://api.deepai.org/api/text2img",
                headers={"api-key": config.DEEPAI_API_KEY},
                data={"text": prompt},
                timeout=60,
            )
            logger.debug(f"DeepAI API response: {response.json()}")
            response.raise_for_status()
        except httpx.HTTPError as e:
            logger.error(f"Failed to generate image: {e}")
            raise APIResponseError(
                f"DeepAI API failed with status code {response.status_code}"
            ) from e
        except JSONDecodeError as e:
            logger.error(f"Failed to decode DeepAI API response: {e}")
            raise APIResponseError("DeepAI API returned invalid JSON") from e
        return response.json()


async def generate_and_add_to_post(
    email: str,
    post_id: int,
    post_url: str,
    database: Database,
    prompt: str = "A blue british shorthair cat is sitting on a couch",
):
    try:
        image_data = await _generate_cute_creature_api(prompt)
    except APIResponseError:
        return await send_simple_email(
            email,
            "Failed to generate image",
            f"Hi {email},\n\nWe encountered an error while generating the image for your post.",
        )

    logger.debug("Connecting to database to add image to post")

    query = (
        post_table.update()
        .where(post_table.c.id == post_id)
        .values(image_url=image_data.get("output_url"))
    )

    logger.debug(query)
    await database.execute(query)
    logger.debug("Database connection in background task closed")

    await send_simple_email(
        email,
        "Image added to your post",
        f"Hi {email},\n\nThe image has been successfully added to your post. You can view it here: {post_url}",
    )

    return image_data
