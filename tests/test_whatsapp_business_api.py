"""
Test script for WhatsApp Business API integration

This script provides utilities to test the WhatsApp Business API integration.
Run this to verify your setup is working correctly.
"""

import asyncio
import json
from typing import Any, Dict

import httpx

from app.clients.whatsapp import WhatsAppClient
from app.core.config import settings
from app.schemas.whatsapp import (
    WhatsAppChange,
    WhatsAppContact,
    WhatsAppEntry,
    WhatsAppMessage,
    WhatsAppMetadata,
    WhatsAppProfile,
    WhatsAppText,
    WhatsAppValue,
    WhatsAppWebhook,
)


class WhatsAppBusinessAPITester:
    """Test utilities for WhatsApp Business API"""

    def __init__(self):
        self.client = WhatsAppClient()
        self.test_phone = "5511999999999"  # Replace with your test phone number

    def create_mock_text_webhook(self, phone: str, message: str) -> Dict[str, Any]:
        """Create a mock webhook payload for testing"""
        webhook = WhatsAppWebhook(
            object="whatsapp_business_account",
            entry=[
                WhatsAppEntry(
                    id="123456789",
                    changes=[
                        WhatsAppChange(
                            value=WhatsAppValue(
                                messaging_product="whatsapp",
                                metadata=WhatsAppMetadata(
                                    display_phone_number="15551234567",
                                    phone_number_id=settings.WHATSAPP_PHONE_ID,
                                ),
                                contacts=[
                                    WhatsAppContact(
                                        profile=WhatsAppProfile(name="Test User"),
                                        wa_id=phone,
                                    )
                                ],
                                messages=[
                                    WhatsAppMessage(
                                        **{
                                            "from": phone,
                                            "id": "wamid.HBgNTEST123",
                                            "timestamp": "1234567890",
                                            "type": "text",
                                            "text": WhatsAppText(body=message),
                                        }
                                    )
                                ],
                            ),
                            field="messages",
                        )
                    ],
                )
            ],
        )
        return webhook.model_dump(by_alias=True)

    async def test_send_text(self, phone: str, message: str):
        """Test sending a text message"""
        print(f"\n🧪 Testing send_text to {phone}")
        try:
            response = await self.client.send_text(phone, message)
            print(f"✅ Success: {json.dumps(response, indent=2)}")
            return response
        except Exception as e:
            print(f"❌ Error: {str(e)}")
            return None

    async def test_send_reaction(self, phone: str, message_id: str, emoji: str = "👍"):
        """Test sending a reaction"""
        print(f"\n🧪 Testing send_reaction to {phone}")
        try:
            response = await self.client.send_reaction(phone, emoji, message_id)
            print(f"✅ Success: {json.dumps(response, indent=2)}")
            return response
        except Exception as e:
            print(f"❌ Error: {str(e)}")
            return None

    async def test_send_image(self, phone: str, image_url: str, caption: str = None):
        """Test sending an image"""
        print(f"\n🧪 Testing send_image to {phone}")
        try:
            response = await self.client.send_image(phone, image_url, caption)
            print(f"✅ Success: {json.dumps(response, indent=2)}")
            return response
        except Exception as e:
            print(f"❌ Error: {str(e)}")
            return None

    async def test_webhook_endpoint(self, webhook_data: Dict[str, Any]):
        """Test the webhook endpoint with mock data"""
        print("\n🧪 Testing webhook endpoint")
        try:
            async with httpx.AsyncClient() as client:
                # Replace with your actual webhook URL
                webhook_url = "http://localhost:8000/messages/webhooks/whatsapp"
                response = await client.post(webhook_url, json=webhook_data)
                print(f"✅ Webhook response: {response.status_code}")
                print(f"   Body: {response.text}")
                return response
        except Exception as e:
            print(f"❌ Error: {str(e)}")
            return None

    async def verify_configuration(self):
        """Verify that all required configuration is present"""
        print("\n🔍 Verifying Configuration...")

        errors = []

        if not settings.WHATSAPP_PHONE_ID:
            errors.append("❌ WHATSAPP_PHONE_ID is not set")
        else:
            print(f"✅ WHATSAPP_PHONE_ID: {settings.WHATSAPP_PHONE_ID}")

        if not settings.WHATSAPP_ACCESS_TOKEN:
            errors.append("❌ WHATSAPP_ACCESS_TOKEN is not set")
        else:
            print(f"✅ WHATSAPP_ACCESS_TOKEN: {settings.WHATSAPP_ACCESS_TOKEN[:10]}...")

        if not settings.WHATSAPP_VERIFY_TOKEN:
            errors.append("❌ WHATSAPP_VERIFY_TOKEN is not set")
        else:
            print(f"✅ WHATSAPP_VERIFY_TOKEN: {settings.WHATSAPP_VERIFY_TOKEN}")

        if errors:
            print("\n❌ Configuration errors found:")
            for error in errors:
                print(f"   {error}")
            return False

        print("\n✅ All configuration is valid!")
        return True

    async def run_all_tests(self):
        """Run all tests"""
        print("=" * 60)
        print("WhatsApp Business API Integration Tests")
        print("=" * 60)

        # Verify configuration
        if not await self.verify_configuration():
            print("\n⚠️  Please fix configuration errors before running tests")
            return

        # Test sending text
        response = await self.test_send_text(
            self.test_phone, "Hello! This is a test message from Nutri Agent Engine."
        )

        # If we got a response, test reaction
        if response and "messages" in response:
            message_id = response["messages"][0]["id"]
            await asyncio.sleep(1)  # Small delay
            await self.test_send_reaction(self.test_phone, message_id, "👍")

        # Test mock webhook
        print("\n" + "=" * 60)
        print("Testing Mock Webhook")
        print("=" * 60)
        webhook_data = self.create_mock_text_webhook(
            self.test_phone, "This is a test message"
        )
        print(f"\n📦 Mock webhook payload:")
        print(json.dumps(webhook_data, indent=2))

        print("\n✅ All tests completed!")
        print("\n💡 Next steps:")
        print("   1. Check if you received the WhatsApp messages")
        print(
            "   2. Test the actual webhook by sending a message to your WhatsApp number"
        )
        print("   3. Check your application logs for any errors")

    async def close(self):
        """Clean up resources"""
        await self.client.close()


async def main():
    """Main test function"""
    tester = WhatsAppBusinessAPITester()
    try:
        await tester.run_all_tests()
    finally:
        await tester.close()


if __name__ == "__main__":
    print(
        "\n⚠️  Make sure to update test_phone in the script with your actual test number!"
    )
    print(
        "⚠️  Also ensure your .env file has the correct WhatsApp Business API credentials\n"
    )

    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\n👋 Tests interrupted by user")
    except Exception as e:
        print(f"\n❌ Test failed with error: {str(e)}")
        import traceback

        traceback.print_exc()
