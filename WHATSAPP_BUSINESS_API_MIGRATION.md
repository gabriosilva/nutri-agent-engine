# WhatsApp Business API Migration Guide

This document describes the migration from a custom WhatsApp API to the official WhatsApp Business API.

## Overview

The application has been updated to use the official WhatsApp Business Cloud API (Graph API) instead of a third-party WhatsApp service.

## Changes Made

### 1. Schema Updates (`app/schemas/whatsapp.py`)

- **New Models**: Added complete WhatsApp Business API webhook models:
  - `WhatsAppWebhook`: Main webhook payload structure
  - `WhatsAppEntry`, `WhatsAppChange`, `WhatsAppValue`: Webhook hierarchy
  - `WhatsAppMessage`: Incoming message structure with support for:
    - Text messages
    - Images
    - Audio
    - Documents
    - Stickers
    - Videos
    - Locations
    - Reactions
  - `WhatsAppStatus`: Message status updates (sent, delivered, read, failed)
  - `WhatsAppMetadata`: Phone number information
  - `WhatsAppContact`: Contact profile information

### 2. Client Updates (`app/clients/whatsapp.py`)

The WhatsApp client has been completely rewritten to use the Graph API:

**New Methods:**
- `send_text()`: Send text messages with optional reply context
- `send_reaction()`: Send emoji reactions to messages
- `send_image()`: Send images with optional captions
- `mark_as_read()`: Mark messages as read
- `download_media()`: Download media files from WhatsApp

**API Format:**
```python
# Old format (custom API)
await client.send_text(phone, message, messageId, delayTyping)

# New format (WhatsApp Business API)
await client.send_text(phone, message, reference_message_id, delay_typing)
```

### 3. Webhook Routes (`app/routes/messages.py`)

**New Endpoints:**

1. **GET `/messages/webhooks/whatsapp`**: Webhook verification
   - Required by Facebook/Meta to verify your webhook
   - Returns the challenge token if verification succeeds

2. **POST `/messages/webhooks/whatsapp`**: Receive webhook events
   - Processes incoming messages and status updates
   - Filters out status updates (only processes user messages)
   - Extracts message content based on type

### 4. Service Updates (`app/services/food_assistant_service.py`)

**New Method:**
- `process_whatsapp_business_message()`: Handles WhatsApp Business API message format

**Changes:**
- Phone number extracted from `message.from_` field
- Message content extracted based on `message.type`
- Media handling updated for WhatsApp Business API format
- Message ID references updated to use `message.id`

## Configuration

### Required Environment Variables

Add these to your `.env` file:

```bash
# WhatsApp Business API Configuration
WHATSAPP_PHONE_ID=your_phone_number_id          # e.g., 123456789012345
WHATSAPP_ACCESS_TOKEN=your_access_token          # Your WhatsApp Business API token
WHATSAPP_VERIFY_TOKEN=your_verify_token          # Custom token for webhook verification
WHATSAPP_API_VERSION=v22.0                       # API version (optional, defaults to v22.0)
```

### Getting Your Credentials

1. **Phone Number ID**: Found in your Meta Business Suite > WhatsApp > API Setup
2. **Access Token**: Generate in Meta Business Suite > WhatsApp > API Setup
3. **Verify Token**: Create your own secure random string (e.g., `my_secure_verify_token_123`)

## Webhook Setup

### 1. Configure Webhook in Meta Business Suite

1. Go to Meta Business Suite > WhatsApp > Configuration
2. Click "Edit" next to Webhook
3. Add your webhook URL: `https://yourdomain.com/messages/webhooks/whatsapp`
4. Add your `WHATSAPP_VERIFY_TOKEN`
5. Subscribe to webhook fields:
   - ✅ messages
   - ✅ message_status (optional)

### 2. Test Verification

```bash
# Meta will send a GET request like this:
curl "https://yourdomain.com/messages/webhooks/whatsapp?hub.mode=subscribe&hub.verify_token=your_verify_token&hub.challenge=CHALLENGE_ACCEPTED"

# Your webhook should return: CHALLENGE_ACCEPTED
```

## Message Format Examples

### Incoming Text Message

```json
{
  "object": "whatsapp_business_account",
  "entry": [{
    "id": "WHATSAPP_BUSINESS_ACCOUNT_ID",
    "changes": [{
      "value": {
        "messaging_product": "whatsapp",
        "metadata": {
          "display_phone_number": "15551234567",
          "phone_number_id": "123456789012345"
        },
        "contacts": [{
          "profile": {"name": "John Doe"},
          "wa_id": "5511999999999"
        }],
        "messages": [{
          "from": "5511999999999",
          "id": "wamid.HBgN...",
          "timestamp": "1234567890",
          "type": "text",
          "text": {"body": "Hello!"}
        }]
      },
      "field": "messages"
    }]
  }]
}
```

### Incoming Image Message

```json
{
  "messages": [{
    "from": "5511999999999",
    "id": "wamid.HBgN...",
    "timestamp": "1234567890",
    "type": "image",
    "image": {
      "caption": "Check out this meal!",
      "mime_type": "image/jpeg",
      "sha256": "...",
      "id": "media_id_123",
      "url": "https://..."
    }
  }]
}
```

## Sending Messages

### Send Text Message

```python
from app.clients.whatsapp import client

# Simple message
await client.send_text(
    phone="5511999999999",
    message="Hello, this is a test message!"
)

# Reply to a message
await client.send_text(
    phone="5511999999999",
    message="This is a reply",
    reference_message_id="wamid.HBgN..."
)
```

### Send Reaction

```python
await client.send_reaction(
    phone="5511999999999",
    reaction="👍",
    message_id="wamid.HBgN..."
)
```

### Send Image

```python
await client.send_image(
    phone="5511999999999",
    image_url="https://example.com/image.jpg",
    caption="Check this out!"
)
```

## Testing

### Using cURL

```bash
# Send a text message
curl -X POST "https://graph.facebook.com/v22.0/YOUR_PHONE_ID/messages" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \
  -d '{
    "messaging_product": "whatsapp",
    "recipient_type": "individual",
    "to": "5511999999999",
    "type": "text",
    "text": { "body": "Hello, this is a test message!" }
  }'

# Send a reaction
curl -X POST "https://graph.facebook.com/v22.0/YOUR_PHONE_ID/messages" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \
  -d '{
    "messaging_product": "whatsapp",
    "to": "5511999999999",
    "type": "reaction",
    "reaction": {
      "message_id": "wamid.HBgN...",
      "emoji": "👍"
    }
  }'
```

## Migration Checklist

- [ ] Update environment variables with WhatsApp Business API credentials
- [ ] Configure webhook in Meta Business Suite
- [ ] Test webhook verification (GET endpoint)
- [ ] Test receiving messages (POST endpoint)
- [ ] Test sending messages
- [ ] Test media handling (images, audio)
- [ ] Test reactions
- [ ] Monitor error logs for any issues
- [ ] Remove old WhatsApp service dependencies (if any)

## Important Notes

### Phone Number Format
- Phone numbers should include country code
- No `+` sign or spaces
- Example: `5511999999999` (Brazil mobile)

### Message IDs
- WhatsApp message IDs are long strings starting with `wamid.`
- Store these for reply functionality and reactions

### Media Handling
- Media files are not directly included in webhooks
- You receive a `media_id` or `url`
- Use `download_media()` to fetch the actual file if needed
- Media URLs expire after a certain time

### Rate Limits
- WhatsApp Business API has rate limits based on your tier
- Start with conservative message volumes
- Monitor for rate limit errors (HTTP 429)

### Status Updates
- The webhook receives both messages and status updates
- Filter by checking if `value.messages` exists and `value.statuses` is empty
- Status types: `sent`, `delivered`, `read`, `failed`

## Troubleshooting

### Webhook Not Receiving Messages
1. Check that webhook URL is publicly accessible
2. Verify webhook is subscribed to `messages` field
3. Check firewall/security settings
4. Review Meta Business Suite webhook logs

### Messages Not Sending
1. Verify `WHATSAPP_ACCESS_TOKEN` is valid
2. Check `WHATSAPP_PHONE_ID` is correct
3. Ensure phone number format is correct (no +, spaces)
4. Check if you have permission to message the user (24-hour window)

### Media Not Loading
1. Media URLs expire quickly - download immediately
2. Use `download_media()` method with media ID
3. Check access token permissions

## Resources

- [WhatsApp Business Platform Documentation](https://developers.facebook.com/docs/whatsapp)
- [Cloud API Reference](https://developers.facebook.com/docs/whatsapp/cloud-api/reference)
- [Webhook Setup Guide](https://developers.facebook.com/docs/whatsapp/cloud-api/guides/set-up-webhooks)
- [Message Templates](https://developers.facebook.com/docs/whatsapp/message-templates)

## Support

For issues related to:
- **WhatsApp API**: Check Meta Business Suite support
- **Application Integration**: Review application logs and this migration guide