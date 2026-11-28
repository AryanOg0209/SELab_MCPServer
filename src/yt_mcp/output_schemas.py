"""Published MCP payload contracts (SRS 3.3).

Tool handlers continue to return CallToolResult for text and error compatibility.
These types describe and validate the structured payload without transforming it.
"""

from __future__ import annotations

from typing import Any, Generic, Literal, NotRequired, TypeVar

from pydantic import ConfigDict, RootModel
from typing_extensions import TypedDict


class ErrorDetail(TypedDict):
    code: str
    message: str
    next_action: str
    details: NotRequired[dict[str, Any]]


class Failure(TypedDict):
    ok: Literal[False]
    error: ErrorDetail


Success = TypeVar("Success")


class ToolOutput(RootModel[Success | Failure], Generic[Success]):
    model_config = ConfigDict(json_schema_extra={"type": "object"})


class Ok(TypedDict):
    ok: Literal[True]


class QuotaEstimate(TypedDict):
    units: int
    search: int


class PublicVideo(TypedDict):
    video_id: str
    url: str
    title: str
    channel_id: str
    channel_title: str
    published_at: str | None
    duration_minutes: float | None
    category: str | None
    tags: list[str]
    language: str | None
    description_excerpt: str


class VideoStatistics(TypedDict):
    view_count: int | None
    like_count: int | None


class VideoDetails(Ok, PublicVideo):
    duration_seconds: int | None
    category_id: str | None
    default_language: str | None
    default_audio_language: str | None
    live_broadcast_content: str
    statistics_reported_by_youtube: VideoStatistics
    summary_basis: str
    untrusted_text_notice: str


class PublicChannel(TypedDict):
    channel_id: str
    url: str
    title: str
    handle: str | None
    subscriber_count: int | None
    video_count: int | None
    statistics_hidden: bool
    topics: list[str]


class Similarity(TypedDict):
    similarity: float
    score_components: dict[str, float | None]
    why_similar: list[str]


class SimilarVideo(PublicVideo, Similarity):
    pass


class SimilarChannel(PublicChannel, Similarity):
    pass


class Discovery(Ok):
    result_count: int
    search_query_used: str
    score_label: str
    weights: dict[str, float]
    method: str
    quota_estimate: QuotaEstimate
    untrusted_text_notice: str


class SimilarVideos(Discovery):
    source: PublicVideo
    results: list[SimilarVideo]
    excluded: dict[str, int]


class SimilarChannels(Discovery):
    source: PublicChannel
    results: list[SimilarChannel]
    notes: list[str]


class PlaylistReadFailure(TypedDict):
    title: str
    error_code: str


class SignalSource(TypedDict):
    status: Literal["ok", "empty", "unavailable", "partial"]
    count: int
    reason: NotRequired[str]
    sample_limit: NotRequired[int]
    playlists_inspected: NotRequired[int]
    playlist_limit: NotRequired[int]
    per_playlist_limit: NotRequired[int]
    sample_capped: NotRequired[bool]
    failed_playlists: NotRequired[list[PlaylistReadFailure]]


class NoData(Ok):
    status: Literal["no_data"]
    message: str
    signal_sources: dict[str, SignalSource]
    notice: str


class RecommendedVideo(PublicVideo):
    relevance: float
    score_components: dict[str, float]
    why_recommended: list[str]


class ChannelCount(TypedDict):
    channel: str
    count: int


class InterestProfile(TypedDict):
    top_terms: list[str]
    top_channels_in_likes_and_playlists: list[ChannelCount]
    subscribed_channels_considered: int


class Recommendations(Ok):
    status: Literal["ok"]
    recommendations: list[RecommendedVideo]
    result_count: int
    interest_profile: InterestProfile
    signal_sources: dict[str, SignalSource]
    notice: str
    score_label: str
    quota_estimate: QuotaEstimate
    untrusted_text_notice: str


class AnalysisSummary(TypedDict):
    liked_videos_analysed: int
    subscriptions_analysed: int
    playlists_analysed: int
    playlist_items_analysed: int
    source: str


Item = TypeVar("Item")


class SourcedItems(TypedDict, Generic[Item]):
    source: str
    items: list[Item]


class ChannelVideos(TypedDict):
    channel: str
    videos: int


class CategoryVideos(TypedDict):
    category: str
    videos: int


class DurationPreferences(TypedDict):
    source: str
    videos_with_duration: int
    median_minutes: NotRequired[float]
    mean_minutes: NotRequired[float]
    buckets: NotRequired[dict[str, int]]
    preferred_bucket: NotRequired[str]
    note: NotRequired[str]


Period = TypedDict("Period", {"from": str, "to": str, "count": int})


class Comparison(TypedDict):
    current_period: Period
    previous_period: Period
    change_percent: float | None


class PeriodComparison(TypedDict):
    period_days: int
    new_subscriptions: Comparison
    playlist_additions: Comparison


class Trends(TypedDict):
    source: str
    coverage: str
    subscriptions_with_timestamps: int
    playlist_additions_with_timestamps: int
    subscriptions_by_month: dict[str, int]
    playlist_additions_by_month: dict[str, int]
    period_comparison: PeriodComparison
    likes: str


class SubscriptionDetails(TypedDict):
    channel: str
    subscribed_at: str | None


class AccountPlaylist(TypedDict):
    title: str
    item_count: int | None
    privacy: str | None


class Availability(TypedDict):
    sources: dict[str, SignalSource]
    missing_or_inaccessible: list[str]


class Engagement(Ok):
    status: Literal["ok"]
    notice: str
    summary: AnalysisSummary
    top_channels: SourcedItems[ChannelVideos]
    top_categories: SourcedItems[CategoryVideos]
    duration_preferences: DurationPreferences
    trends: Trends
    subscriptions: SourcedItems[SubscriptionDetails]
    playlists: SourcedItems[AccountPlaylist]
    data_availability: Availability
    quota_estimate: QuotaEstimate


class Constraints(TypedDict):
    total_minutes: int
    max_video_minutes: int | None
    language: str | None


class LanguageCoverage(TypedDict):
    requested: str | None
    matching: NotRequired[int]
    total: NotRequired[int]
    basis: NotRequired[str]
    by_language: NotRequired[dict[str, int]]


class PreviewVideo(TypedDict):
    position: int
    video_id: str
    url: str
    title: str
    channel_title: str
    duration: str
    duration_minutes: float
    language: str | None
    topic_relevance: float


class PlaylistPreview(Ok):
    proposal_id: str
    proposal_hash: str
    status: Literal["proposed"]
    expires_at: str
    title: str
    privacy: str
    videos: list[PreviewVideo]
    video_count: int
    total_duration: str
    total_minutes: float
    requested_constraints: Constraints
    language_coverage: LanguageCoverage
    unmet_constraints: list[str]
    excluded_candidates: dict[str, int]
    selection_basis: str
    nothing_written: Literal[True]
    estimated_create_cost_units: int
    confirmation_required: str
    quota_estimate: QuotaEstimate
    untrusted_text_notice: str


class PlaylistEntry(TypedDict):
    position: int
    video_id: str
    title: str | None


class UnfinishedEntry(PlaylistEntry):
    state: str
    error_code: str | None


class PlaylistAnalysis(TypedDict):
    added_total_minutes: float
    requested_total_minutes: int
    source: str


class PlaylistResult(Ok):
    status: Literal["created", "partially_created"]
    playlist_id: str | None
    playlist_url: str | None
    title: str
    privacy: str
    added: list[PlaylistEntry]
    failed_or_skipped: list[UnfinishedEntry]
    added_count: int
    requested_count: int
    already_created: bool
    resumed_existing_playlist: bool
    next_action: NotRequired[str]
    note: NotRequired[str]
    analysis: PlaylistAnalysis


class AuthStarted(Ok):
    action: Literal["start"]
    authorization_url: str | None
    requested_scopes: list[str]
    next_action: str
    simulated: NotRequired[bool]
    redirect_uri: NotRequired[str]
    expires_in_seconds: NotRequired[int]


class AuthRevoked(Ok):
    action: Literal["revoke"]
    revoked_at_google: bool
    local_tokens_deleted: bool
    simulated: NotRequired[bool]


class AuthStatus(TypedDict):
    client_secrets_configured: bool
    authorized: bool
    scopes: list[str]
    can_read_account: bool
    can_create_playlists: bool
    simulated: NotRequired[bool]
    replay_state: NotRequired[str]
    access_token_expires_at: NotRequired[str | None]
    token_file_permissions_ok: NotRequired[bool]
    pending_authorization: NotRequired[bool]
    last_error: NotRequired[str | None]


class Credentials(TypedDict):
    api_key_configured: bool
    oauth_client_configured: bool


class QuotaBucket(TypedDict):
    daily_limit: int
    used: int
    available_for_requests: int
    reserve: NotRequired[int]


class MethodUsage(TypedDict):
    calls: int
    units: int
    search_calls: int


class QuotaStatus(TypedDict):
    mode: str
    quota_day_pacific: str
    resets_at: str
    units: QuotaBucket
    search_calls: QuotaBucket
    exhausted_flag: bool
    by_method: dict[str, MethodUsage]
    note: str


class CacheStatus(TypedDict):
    hits: int
    misses: int
    entries: dict[str, int]


class Limits(TypedDict):
    http_timeout_seconds: float
    http_max_retries: int
    proposal_ttl_seconds: int
    cache_ttl_seconds: dict[str, int]


class ServerStatus(Ok):
    server: str
    version: str
    provider_mode: Literal["live", "replay"]
    network_used: bool
    credentials: Credentials
    auth: AuthStatus
    quota: QuotaStatus
    cache: CacheStatus
    limits: Limits
