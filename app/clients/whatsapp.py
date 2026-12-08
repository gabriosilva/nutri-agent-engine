import base64
from typing import Optional

import httpx

from app.core.config import logger, settings


class WhatsAppClient:
    """Client for WhatsApp Business API"""

    def __init__(self):
        self.phone_id = settings.WHATSAPP_PHONE_ID
        self.access_token = settings.WHATSAPP_ACCESS_TOKEN
        self.api_version = getattr(settings, "WHATSAPP_API_VERSION", "v22.0")
        self.base_url = f"https://graph.facebook.com/{self.api_version}/{self.phone_id}"
        self._client = httpx.AsyncClient(timeout=30.0)

    async def send_text(
        self,
        phone: str,
        message: str,
        reference_message_id: Optional[str] = None,
        delay_typing: int = 0,
    ):
        """
        Send a text message via WhatsApp Business API

        Args:
            phone: Recipient phone number (with country code, no + sign)
            message: Text message to send
            reference_message_id: Optional message ID to reply to
            delay_typing: Deprecated parameter (kept for backward compatibility)
        """
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": phone,
            "type": "text",
            "text": {"body": message},
        }

        # Add context for reply functionality
        if reference_message_id:
            payload["context"] = {"message_id": reference_message_id}

        try:
            response = await self._client.post(
                f"{self.base_url}/messages",
                json=payload,
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {self.access_token}",
                },
            )
            response.raise_for_status()
            result = response.json()
            logger.debug(f"WhatsApp message sent successfully: {result}")
            return result
        except httpx.HTTPStatusError as e:
            logger.error(f"HTTP error sending WhatsApp message: {e.response.text}")
            raise
        except Exception as e:
            logger.error(f"Error sending WhatsApp message: {str(e)}")
            raise

    async def send_reaction(self, phone: str, reaction: str, message_id: str):
        """
        Send a reaction emoji to a specific message

        Args:
            phone: Recipient phone number (with country code, no + sign)
            reaction: Emoji to send as reaction
            message_id: Message ID to react to
        """
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": phone,
            "type": "reaction",
            "reaction": {"message_id": message_id, "emoji": reaction},
        }

        try:
            response = await self._client.post(
                f"{self.base_url}/messages",
                json=payload,
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {self.access_token}",
                },
            )
            response.raise_for_status()
            result = response.json()
            logger.debug(f"WhatsApp reaction sent successfully: {result}")
            return result
        except httpx.HTTPStatusError as e:
            logger.error(f"HTTP error sending WhatsApp reaction: {e.response.text}")
            raise
        except Exception as e:
            logger.error(f"Error sending WhatsApp reaction: {str(e)}")
            raise

    async def send_image(
        self,
        phone: str,
        image_url: str,
        caption: Optional[str] = None,
        reference_message_id: Optional[str] = None,
    ):
        """
        Send an image via WhatsApp Business API

        Args:
            phone: Recipient phone number
            image_url: URL of the image to send
            caption: Optional caption for the image
            reference_message_id: Optional message ID to reply to
        """
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": phone,
            "type": "image",
            "image": {"link": image_url},
        }

        if caption:
            payload["image"]["caption"] = caption

        if reference_message_id:
            payload["context"] = {"message_id": reference_message_id}

        try:
            response = await self._client.post(
                f"{self.base_url}/messages",
                json=payload,
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {self.access_token}",
                },
            )
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.error(f"Error sending WhatsApp image: {str(e)}")
            raise

    async def mark_as_read(self, message_id: str):
        """
        Mark a message as read

        Args:
            message_id: ID of the message to mark as read
        """
        payload = {
            "messaging_product": "whatsapp",
            "status": "read",
            "message_id": message_id,
        }

        try:
            response = await self._client.post(
                f"{self.base_url}/messages",
                json=payload,
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {self.access_token}",
                },
            )
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.error(f"Error marking message as read: {str(e)}")
            raise

    async def download_media(self, media_id: str) -> bytes:
        """
        Download media file from WhatsApp Business API

        The media download process is a two-step operation:
        1. GET the media URL using the media_id
        2. GET the actual media content from the retrieved URL

        Note: Media URLs expire after 7 days and can only be downloaded once.
        After downloading, the URL becomes invalid.

        Args:
            media_id: Media ID from webhook (e.g., "1404606951283912")
                     Found in message.image.id, message.audio.id, etc.

        Returns:
            Media file bytes

        Raises:
            httpx.HTTPStatusError: If the API request fails
            ValueError: If no URL is found in the media info

        Example:
            >>> media_bytes = await client.download_media("1404606951283912")
            >>> # media_bytes contains the raw file data
        """
        try:
            # Step 1: Get the media URL from WhatsApp API
            logger.debug(f"Fetching media URL for media_id: {media_id}")
            response = await self._client.get(
                f"https://graph.facebook.com/{self.api_version}/{media_id}",
                headers={"Authorization": f"Bearer {self.access_token}"},
            )
            response.raise_for_status()
            media_info = response.json()
            media_url = media_info.get("url")

            if not media_url:
                raise ValueError("No URL found in media info")

            logger.debug(f"Retrieved media URL, downloading content...")

            # Step 2: Download the actual media file
            media_response = await self._client.get(
                media_url,
                headers={"Authorization": f"Bearer {self.access_token}"},
            )
            media_response.raise_for_status()

            media_size = len(media_response.content)
            logger.debug(f"Successfully downloaded media: {media_size} bytes")

            return media_response.content
        except httpx.HTTPStatusError as e:
            logger.error(
                f"HTTP error downloading media {media_id}: {e.response.status_code} - {e.response.text}"
            )
            raise
        except Exception as e:
            logger.error(f"Error downloading media {media_id}: {str(e)}")
            raise

    async def get_media_as_base64_url(self, media_id: str, mime_type: str) -> str:
        """
        Download media from WhatsApp and convert to base64 data URL

        This is useful for passing images to LLMs like OpenAI's GPT-4 Vision,
        which accept base64-encoded images in data URL format.

        The process:
        1. Downloads the media using the media_id
        2. Encodes the binary data to base64
        3. Formats it as a data URL: data:{mime_type};base64,{base64_data}

        Args:
            media_id: Media ID from webhook (e.g., "1404606951283912")
            mime_type: MIME type of the media (e.g., 'image/jpeg', 'image/png')
                      Available in message.image.mime_type

        Returns:
            Base64 encoded data URL that can be used directly in LLM API calls
            Format: 'data:image/jpeg;base64,/9j/4AAQSkZJRgABAQAAAQABAAD...'

        Raises:
            Exception: If download or encoding fails

        Example:
            >>> # From webhook: message.image.id = "1404606951283912"
            >>> #              message.image.mime_type = "image/jpeg"
            >>> data_url = await client.get_media_as_base64_url(
            ...     message.image.id,
            ...     message.image.mime_type
            ... )
            >>> # data_url = "data:image/jpeg;base64,/9j/4AAQ..."
            >>> # Can now be passed to OpenAI Vision API
        """
        try:
            logger.info(f"Downloading media {media_id} with mime type {mime_type}")

            # Download the media bytes
            media_bytes = await self.download_media(media_id)

            # Encode to base64
            base64_encoded = base64.b64encode(media_bytes).decode("utf-8")

            # Create data URL (format required by OpenAI and other LLM APIs)
            data_url = f"data:{mime_type};base64,{base64_encoded}"

            logger.info(
                f"Successfully converted media {media_id} to base64 data URL "
                f"(size: {len(media_bytes)} bytes, base64 length: {len(base64_encoded)} chars)"
            )
            return data_url
        except Exception as e:
            logger.error(f"Error converting media {media_id} to base64: {str(e)}")
            raise

    async def close(self):
        """Close the HTTP client"""
        await self._client.aclose()


# Global client instance
client = WhatsAppClient()
