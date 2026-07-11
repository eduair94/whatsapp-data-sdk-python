"""Typed response shapes (``TypedDict``).

The API returns plain JSON; these give editors/type-checkers structure without
runtime overhead. Every key is optional (``total=False``) because the API
enriches records on demand — treat responses as dicts and branch on presence.
"""

from __future__ import annotations

import base64
from dataclasses import dataclass
from typing import Any, Dict, List, Optional
from typing import TypedDict

CheckMode = str  # "cacheFirst" | "cacheOnly" | "live"


class WhatsAppId(TypedDict, total=False):
    server: str
    user: str
    _serialized: str


class WhatsAppEntry(TypedDict, total=False):
    number: str
    phone: str
    about: Optional[str]
    countryCode: str
    date: str
    creation_date: str
    lastQueried: str
    id: WhatsAppId
    exists: bool
    error: str
    reason: str
    code: str
    status: int
    cached: bool
    isBusiness: bool
    isEnterprise: bool
    isGroup: bool
    isUser: bool
    isWAContact: bool
    isVerified: bool
    isBlocked: bool
    image_status: str
    profilePic: str
    urlImage: str
    base64image: str
    md5Image: str
    name: str
    type: str
    deviceCount: int
    pictureHistory: List[Dict[str, Any]]
    aboutHistory: List[Dict[str, Any]]
    businessProfile: Dict[str, Any]
    faceAnalysis: Dict[str, Any]
    carrier: Dict[str, Any]
    telegram: Dict[str, Any]
    distance: float
    # cache-aware lookups add this:
    _source: str  # "cache" | "live"


class CarrierLookupResponse(TypedDict, total=False):
    success: bool
    phone: str
    country: str
    countryCode: str
    carrier: str
    location: str
    lineType: str
    valid: bool
    formatted: Dict[str, Any]
    metadata: Dict[str, Any]


class CarrierAltResponse(TypedDict, total=False):
    success: bool
    phone: str
    country: str
    countryCode: str
    operator: str
    lineType: str
    reports: int
    consultedTimes: int
    lastConsulted: str
    valid: bool
    formatted: Dict[str, Any]
    pagination: Dict[str, Any]
    metadata: Dict[str, Any]


class DeviceCountResponse(TypedDict, total=False):
    success: bool
    number: str
    deviceCount: int
    lastUpdated: str
    fromCache: bool
    history: List[Dict[str, Any]]
    error: str
    status: int


class OsintInfoResponse(TypedDict, total=False):
    success: bool
    phone_number: str
    hasWhatsapp: bool
    isBanned: bool
    error: Any
    metadata: Dict[str, Any]


class BreachSource(TypedDict, total=False):
    name: str
    breach_date: Optional[str]
    unverified: int
    passwordless: int
    compilation: int


class BreachRecord(TypedDict, total=False):
    source: BreachSource
    fields: List[str]
    email: str
    username: str
    password: str
    name: str
    first_name: str
    last_name: str
    address: str
    phone: str
    country: str
    telegram_id: str


class PhoneBreachesResponse(TypedDict, total=False):
    success: bool
    found: int
    quota: int
    result: List[BreachRecord]
    error: str


class TelegramNumberResult(TypedDict, total=False):
    error: str
    countryCode: str
    phone: str
    id: Any
    username: str
    first_name: str
    last_name: str
    verified: bool
    premium: bool
    bot: bool
    hasPhoto: bool
    photoUrl: str


class TelegramCheckResponse(TypedDict, total=False):
    success: bool
    data: Dict[str, TelegramNumberResult]
    phoneValidation: Dict[str, Any]
    trackingStats: Dict[str, Any]


class BulkLiveResult(TypedDict, total=False):
    success: bool
    number: str
    hasWhatsapp: bool
    error: str
    db: bool
    businessProfile: Dict[str, Any]


class BulkDbResult(TypedDict, total=False):
    number: str
    isValid: bool
    exists: bool
    lastCheck: str
    dbError: str
    error: str
    data: WhatsAppEntry


class BulkDbResponse(TypedDict, total=False):
    success: bool
    data: Dict[str, Any]


class PageInfo(TypedDict, total=False):
    docs: List[WhatsAppEntry]
    totalDocs: Optional[int]
    limit: int
    page: int
    totalPages: Optional[int]
    hasNextPage: bool
    hasPrevPage: bool
    nextPage: Optional[int]
    prevPage: Optional[int]
    pagingCounter: int


class PaginatedResponse(TypedDict, total=False):
    success: bool
    data: PageInfo
    error: str


class ProximitySearchResponse(TypedDict, total=False):
    success: bool
    data: Dict[str, Any]


class DriveFolder(TypedDict, total=False):
    url: str
    name: str
    type: str


class DriveFolderInfoResponse(TypedDict, total=False):
    success: bool
    name: str
    description: str
    driveFolder: DriveFolder
    access: Dict[str, Any]
    timestamp: str


@dataclass
class PictureResult:
    """Result of :meth:`get_last_picture` — raw JPEG bytes plus metadata."""

    content: bytes
    content_type: str

    def to_data_uri(self) -> str:
        """Return a ``data:`` URI ready for an ``<img src>``."""
        encoded = base64.b64encode(self.content).decode("ascii")
        return f"data:{self.content_type};base64,{encoded}"
