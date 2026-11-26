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
    #: WhatsApp username (the @handle). Present only where WhatsApp has rolled
    #: out usernames and only when the account set one; most records have none.
    username: str
    type: str
    deviceCount: int
    pictureHistory: List[Dict[str, Any]]
    aboutHistory: List[Dict[str, Any]]
    businessProfile: Dict[str, Any]
    faceAnalysis: Dict[str, Any]
    carrier: Dict[str, Any]
    telegram: Dict[str, Any]
    #: LinkedIn profiles matching the number, present when the profile lookup
    #: requested ``linkedin=True``. Branch on ``success``: ``True`` = ``profiles``
    #: (at most 3) and ``count``; ``None`` = ``error`` (no match, or the index is
    #: unavailable).
    linkedin: LinkedInLookupResult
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


class FacebookLeakBusiness(TypedDict, total=False):
    """Business details from the WhatsApp record of a Facebook leak row."""

    name: str
    description: str
    email: str
    website: str  # websites joined with "; "
    address: str
    categories: str  # category names joined with ", "


class FacebookLeakWhatsAppSummary(TypedDict, total=False):
    """What the WhatsApp cache holds for a Facebook leak row's number."""

    status: str  # "found" (a WhatsApp account) | "notOnWhatsapp" (checked, no account)
    name: str
    #: WhatsApp username (@handle), where WhatsApp offers usernames and the
    #: account set one.
    username: str
    about: str
    countryCode: str
    isBusiness: bool
    isEnterprise: bool
    photoUrl: str  # archived profile photo
    checkedAt: str  # ISO 8601, when the number was last checked on WhatsApp
    business: FacebookLeakBusiness


class FacebookLeakSearchItem(TypedDict, total=False):
    """One row of :meth:`WhatsAppDataClient.search_facebook_leak`."""

    number: str  # digits only, no "+"
    e164: str  # "+" and digits
    regionCode: str
    fbId: str
    firstName: str
    lastName: str
    gender: str
    #: Remaining leak fields (location, region, relationshipStatus, company,
    #: email, birthdate, ...).
    other: Dict[str, str]
    facebookProfile: str  # https://facebook.com/profile.php?id=...
    #: The WhatsApp cache's record for the number. Absent when the number was
    #: never checked on WhatsApp, or the cross-reference was skipped
    #: (``whatsapp=False``) or unavailable (see ``whatsappAvailable``).
    whatsapp: FacebookLeakWhatsAppSummary


class FacebookLeakSearchPage(TypedDict, total=False):
    docs: List[FacebookLeakSearchItem]
    totalDocs: int  # total matches, at most 10,000
    capped: bool  # True when there are more matches than totalDocs
    page: int
    limit: int
    #: False when the WhatsApp cross-reference was skipped or could not be read.
    whatsappAvailable: bool


class FacebookLeakSearchResponse(TypedDict, total=False):
    success: bool
    data: FacebookLeakSearchPage


class LinkedInProfile(TypedDict, total=False):
    """A LinkedIn profile, as returned by the ``linkedin`` profile-lookup flag
    and by :meth:`WhatsAppDataClient.search_linkedin`. Any field can be
    ``None`` when the source has no value."""

    linkedinUrl: Optional[str]
    fullName: Optional[str]
    firstName: Optional[str]
    lastName: Optional[str]
    jobTitle: Optional[str]
    company: Optional[str]
    industry: Optional[str]
    country: Optional[str]
    location: Optional[str]
    skills: Optional[str]
    summary: Optional[str]
    #: Further source columns as the index stores them (snake_case), e.g.
    #: ``emails``, ``phones``, ``mobile``, ``gender``, ``job_start_date``,
    #: ``company_website``, ``facebook_url``, ``twitter_url``, ``github_url``,
    #: ``locality``, ``region``.
    details: Optional[Dict[str, Any]]


class LinkedInLookupResult(TypedDict, total=False):
    """``WhatsAppEntry["linkedin"]`` — present when :meth:`get_profile` was
    called with ``linkedin=True``. Branch on ``success``:

    - ``True``: ``profiles`` (at most 3) and ``count``.
    - ``None``: ``error`` (e.g. ``"No LinkedIn profile for this number"``).
      The lookup itself still succeeds.
    """

    success: Optional[bool]
    profiles: List[LinkedInProfile]
    count: int
    error: str


#: What the WhatsApp cache holds for a number of a LinkedIn profile. Same shape
#: as :class:`FacebookLeakWhatsAppSummary`.
LinkedInWhatsAppSummary = FacebookLeakWhatsAppSummary


class LinkedInWhatsAppNumber(TypedDict, total=False):
    """One phone number of a LinkedIn profile, crossed with the WhatsApp cache."""

    number: str  # the profile's number, E.164 ("+" and digits)
    #: ``"found"`` (a WhatsApp account) | ``"notOnWhatsapp"`` (checked, no
    #: account) | ``"absent"`` (the number was never checked on WhatsApp).
    status: str
    summary: LinkedInWhatsAppSummary  # absent when status is "absent"


class LinkedInWhatsAppInfo(TypedDict, total=False):
    """The WhatsApp cross-reference of a :class:`LinkedInSearchItem`."""

    checked: bool  # at least one number has a record in the WhatsApp dataset
    onWhatsapp: bool  # at least one number has a WhatsApp account
    numbers: List[LinkedInWhatsAppNumber]


class LinkedInSearchItem(LinkedInProfile, total=False):
    """One row of :meth:`WhatsAppDataClient.search_linkedin`."""

    id: int  # the profile's id in the dataset (the paging cursor is the last id of a page)
    #: Absent when the profile has no valid phone number, or the cross-reference
    #: was skipped (``whatsapp=False``) or unavailable (see ``whatsappAvailable``).
    whatsapp: LinkedInWhatsAppInfo


class LinkedInSearchPage(TypedDict, total=False):
    docs: List[LinkedInSearchItem]
    #: Number of matches; a lower bound when ``capped`` is True. ``None`` when
    #: the service gave none.
    totalDocs: Optional[int]
    capped: bool  # True when counting stopped early, so totalDocs is a lower bound
    nextCursor: Optional[int]  # send as `cursor` for the next page; None on the last page
    limit: int  # profiles asked for per page (at most 10 for a `number` lookup)
    #: False when the WhatsApp cross-reference was skipped or could not be read.
    whatsappAvailable: bool
    #: False while the dataset is still being indexed: the newest profiles may be missing.
    indexComplete: bool


class LinkedInSearchResponse(TypedDict, total=False):
    success: bool
    data: LinkedInSearchPage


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
