from fastapi import APIRouter, BackgroundTasks, HTTPException, Query, Request
from fastapi.responses import JSONResponse, PlainTextResponse

import app.schemas.whatsapp as whatsapp_schemas
from app.core.config import logger, settings
from app.services.food_assistant_service import AssistantService

logger.debug("Importing messages routes")

router = APIRouter(
    prefix="/messages",
    tags=["messages"],
)


@router.get("/webhooks/whatsapp")
async def verify_whatsapp_webhook(
    request: Request,
    mode: str = Query(None, alias="hub.mode"),
    token: str = Query(None, alias="hub.verify_token"),
    challenge: str = Query(None, alias="hub.challenge"),
):
    """
    Webhook verification endpoint for WhatsApp Business API.
    Facebook/Meta sends a GET request to verify the webhook.
    """
    logger.info(f"Webhook verification request: mode={mode}, token={token}")

    # Get verify token from settings (you should set this in your config)
    verify_token = getattr(settings, "WHATSAPP_VERIFY_TOKEN", "your_verify_token")

    if mode == "subscribe" and token == verify_token:
        logger.info("Webhook verified successfully")
        return PlainTextResponse(content=challenge, status_code=200)

    logger.warning("Webhook verification failed")
    raise HTTPException(status_code=403, detail="Verification failed")


@router.post("/webhooks/whatsapp")
async def receive_whatsapp_webhook(
    webhook: dict,
    background_tasks: BackgroundTasks,
):
    """
    Webhook endpoint for WhatsApp Business API.
    Receives incoming messages and status updates.
    """
    logger.info(webhook)
    webhook = whatsapp_schemas.WhatsAppWebhook.model_validate(webhook)
    logger.debug(f"Received webhook: {webhook.model_dump_json()}")

    food_assistant_service = AssistantService()

    # Process each entry in the webhook
    for entry in webhook.entry:
        for change in entry.changes:
            # Only process message changes (not status updates)
            if change.field != "messages":
                continue

            value = change.value

            # Check if this is an incoming message (not a status update)
            if not value.messages or len(value.messages) == 0:
                logger.debug("No messages in webhook, skipping")
                continue

            # Check if this is a status update (ignore those)
            if value.statuses and len(value.statuses) > 0:
                logger.debug("Status update received, skipping")
                continue

            # Process each message
            for message in value.messages:
                # Get contact info if available
                contact_name = None
                if value.contacts and len(value.contacts) > 0:
                    contact_name = value.contacts[0].profile.name

                logger.info(
                    f"Processing message from {message.from_}: "
                    f"type={message.type}, id={message.id}, contact={contact_name}"
                )

                logger.info(f"Message content: {message.model_dump_json()}")

                # Process the message in the background
                background_tasks.add_task(
                    food_assistant_service.process_whatsapp_business_message,
                    message=message,
                    metadata=value.metadata,
                    contact_name=contact_name,
                )

    # Always return 200 OK to acknowledge receipt
    return JSONResponse(content={"status": "received"}, status_code=200)
