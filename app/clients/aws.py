import boto3

from app.core.config import settings, logger

SENDER = settings.SES_SENDER_EMAIL
ses_client = boto3.client("ses", region_name=settings.AWS_REGION)
logger.info("SES client initialized")