from typing import List, Optional

from pydantic import BaseModel, Field


# WhatsApp Business API Webhook Models
class WhatsAppProfile(BaseModel):
    name: str


class WhatsAppContact(BaseModel):
    profile: WhatsAppProfile
    wa_id: str


class WhatsAppText(BaseModel):
    body: str


class WhatsAppImage(BaseModel):
    caption: Optional[str] = None
    mime_type: str
    sha256: str
    id: str
    url: Optional[str] = None


class WhatsAppAudio(BaseModel):
    mime_type: str
    sha256: str
    id: str
    url: Optional[str] = None
    voice: Optional[bool] = None


class WhatsAppDocument(BaseModel):
    filename: str
    mime_type: str
    sha256: str
    id: str
    url: Optional[str] = None


class WhatsAppSticker(BaseModel):
    mime_type: str
    sha256: str
    id: str
    url: Optional[str] = None
    animated: Optional[bool] = None


class WhatsAppVideo(BaseModel):
    caption: Optional[str] = None
    mime_type: str
    sha256: str
    id: str
    url: Optional[str] = None


class WhatsAppLocation(BaseModel):
    longitude: float
    latitude: float
    name: Optional[str] = None
    address: Optional[str] = None


class WhatsAppReaction(BaseModel):
    message_id: str
    emoji: str


class WhatsAppContext(BaseModel):
    """Context for replied messages"""

    message_id: str
    from_: Optional[str] = Field(None, alias="from")


class WhatsAppMessage(BaseModel):
    from_: str = Field(..., alias="from")
    id: str
    timestamp: str
    type: str
    context: Optional[WhatsAppContext] = None
    text: Optional[WhatsAppText] = None
    image: Optional[WhatsAppImage] = None
    audio: Optional[WhatsAppAudio] = None
    document: Optional[WhatsAppDocument] = None
    sticker: Optional[WhatsAppSticker] = None
    video: Optional[WhatsAppVideo] = None
    location: Optional[WhatsAppLocation] = None
    reaction: Optional[WhatsAppReaction] = None


class WhatsAppPricing(BaseModel):
    billable: bool
    pricing_model: str
    category: str
    type: Optional[str] = None


class WhatsAppStatus(BaseModel):
    id: str
    status: str
    timestamp: str
    recipient_id: str
    pricing: Optional[WhatsAppPricing] = None


class WhatsAppMetadata(BaseModel):
    display_phone_number: str
    phone_number_id: str


class WhatsAppValue(BaseModel):
    messaging_product: str
    metadata: WhatsAppMetadata
    contacts: Optional[List[WhatsAppContact]] = None
    messages: Optional[List[WhatsAppMessage]] = None
    statuses: Optional[List[WhatsAppStatus]] = None


class WhatsAppChange(BaseModel):
    value: WhatsAppValue
    field: str


class WhatsAppEntry(BaseModel):
    id: str
    changes: List[WhatsAppChange]


class WhatsAppWebhook(BaseModel):
    object: str
    entry: List[WhatsAppEntry]


# Verification webhook query params
class WhatsAppVerification(BaseModel):
    mode: str = Field(..., alias="hub.mode")
    token: str = Field(..., alias="hub.verify_token")
    challenge: str = Field(..., alias="hub.challenge")


# Legacy models for internal use (meal tracking, etc.)
class Macronutrients(BaseModel):
    proteins: float
    carbs: float
    fats: float


class MealItem(BaseModel):
    emoji: str
    name: str
    quantity: float
    unit: str
    calories: float
    macronutrients: Macronutrients


class Meal(BaseModel):
    title: str
    description: str
    items: List[MealItem]
    score: Optional[float] = None


class MessageResponseSchema(BaseModel):
    message: str
