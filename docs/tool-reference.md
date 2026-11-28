# Developer / MCP tool reference

All tools return a JSON object with `ok`. On failure `ok` is `false`, MCP `isError` is
`true`, and `error = {code, message, next_action, details?}`. Input and structured output JSON Schemas are advertised by
`tools/list` (e.g. in MCP Inspector). The output schemas cover success responses and the
structured service error envelope. MCP clients can also receive protocol-level errors,
such as a request rejected during SDK argument validation.

## Tools

### `get_video_details`
| Param | Type | Rules |
|---|---|---|
| `video` | string | URL (`watch?v=`, `youtu.be/`, `/shorts/`, `/embed/`, `/live/`) or 11-char ID |

Returns: `video_id, url, title, channel_id, channel_title, published_at, duration_minutes,
duration_seconds, category, category_id, tags[], language, default_language,
default_audio_language, description_excerpt (<= 1500 chars), live_broadcast_content,
statistics_reported_by_youtube{view_count, like_count}, summary_basis, untrusted_text_notice`.
Cost: 1 unit. Errors: `INVALID_VIDEO_REFERENCE`, `VIDEO_NOT_FOUND`.

### `find_similar_videos` (FR-1)
| Param | Type | Default | Rules |
|---|---|---|---|
| `video` | string | - | as above |
| `max_results` | int | 10 | 1-25 |
| `candidate_pool` | int | 25 | 5-50 |

Returns: `source{...}, results[]{...video fields, similarity, score_components{text, tags,
category, duration}, why_similar[]}, result_count, search_query_used, excluded{source_video,
duplicate, unavailable_private_deleted_or_live, below_similarity_threshold}, score_label,
weights, method, quota_estimate`. Cost: <= 2 units + 1 search call.

### `find_similar_channels` (FR-2)
| Param | Type | Default | Rules |
|---|---|---|---|
| `channel` | string | - | `youtube.com/@handle`, `/channel/UC...`, `/user/name`, `@handle`, bare handle, `UC` + 22 chars. `/c/` URLs are rejected with guidance |
| `max_results` | int | 5 | 1-10 |
| `candidate_pool` | int | 10 | 3-20 |

Returns: `source{channel_id, title, handle, subscriber_count, statistics_hidden, topics},
results[]{..., similarity, score_components{text, topics, size}, why_similar[]}, notes[]`.
Cost: about 3 + pool units + 1 search call. Errors: `INVALID_CHANNEL_REFERENCE`, `CHANNEL_NOT_FOUND`.

### `recommend_videos` (FR-3, OAuth `youtube.readonly`)
| Param | Type | Default | Rules |
|---|---|---|---|
| `max_results` | int | 10 | 1-25 |

Returns `status: "ok"` with `recommendations[]{..., relevance, score_components, why_recommended[]},
interest_profile{top_terms, top_channels_in_likes_and_playlists, subscribed_channels_considered},
signal_sources{liked_videos|subscriptions|playlists|playlist_items|playlist_videos: {status, count, reason?}}, notice`,
or `status: "no_data"` with a message. Cost: about 7 units + 2 search calls.
Errors: `AUTH_REQUIRED`, `AUTH_EXPIRED`, `INSUFFICIENT_SCOPE`, `QUOTA_*`.

### `analyze_engagement` (FR-4, OAuth `youtube.readonly`)
| Param | Type | Default | Rules |
|---|---|---|---|
| `period_days` | int | 90 | 7-365 |

Returns: `summary, top_channels{source, items}, top_categories{source, items},
duration_preferences{median_minutes, mean_minutes, buckets, preferred_bucket},
trends{subscriptions_by_month, playlist_additions_by_month, period_comparison, likes},
subscriptions{source: "reported by YouTube"}, playlists, data_availability, notice`.
Every section carries a `source` label (`app-computed` or `reported by YouTube`).

### `propose_playlist` (FR-5, no write)
| Param | Type | Default | Rules |
|---|---|---|---|
| `topic` | string | - | 2-100 chars |
| `total_minutes` | int | - | 5-600 (the total is never exceeded) |
| `max_video_minutes` | int / null | null | 1-`total_minutes` |
| `language` | string / null | null | `en`, `hi`, `pt-BR`... (videos without language metadata are excluded, not guessed) |
| `privacy` | string | `private` | `private`, `unlisted`, `public` |
| `title` | string / null | `<topic> - <N> min (YT-MCP)` | 1-150 chars |

Returns: `proposal_id, proposal_hash, status: "proposed", expires_at, title, privacy,
videos[]{position, video_id, url, title, channel_title, duration, duration_minutes, language,
topic_relevance}, video_count, total_duration, total_minutes, requested_constraints,
language_coverage, unmet_constraints[], excluded_candidates{}, selection_basis,
nothing_written: true, estimated_create_cost_units, confirmation_required`.
Cost: 1-2 units + 1-2 search calls.

### `create_playlist` (FR-5, OAuth `youtube`)
| Param | Type | Default | Rules |
|---|---|---|---|
| `proposal_id` | string | - | 32 hex chars from `propose_playlist` |
| `proposal_hash` | string | - | 64 hex chars from `propose_playlist` |
| `confirmed` | **boolean** | `false` | must be JSON `true`; strings like `"true"` are rejected |

Returns: `status: "created" | "partially_created", playlist_id, playlist_url, title, privacy,
added[], failed_or_skipped[]{position, video_id, title, state, error_code}, added_count,
requested_count, already_created, resumed_existing_playlist, next_action?, analysis`.
Cost: 1 + 50 + 50 x videos units (pre-checked before the first write).
Errors: `CONFIRMATION_REQUIRED`, `PROPOSAL_NOT_FOUND`, `PROPOSAL_CHANGED`, `PROPOSAL_EXPIRED`,
`EMPTY_PROPOSAL`, `AUTH_REQUIRED`, `INSUFFICIENT_SCOPE`, `NO_CHANNEL`, `QUOTA_BUDGET_EXCEEDED`.

### `auth_start` (FR-6)
| Param | Type | Default | Rules |
|---|---|---|---|
| `scopes` | string | `read` | `read` (`youtube.readonly`) or `read_write` (+ `youtube`) |
| `revoke` | boolean | `false` | `true` revokes at Google and deletes stored tokens |

Live: returns `authorization_url, redirect_uri (127.0.0.1 loopback), requested_scopes,
expires_in_seconds: 300, next_action`. Replay: simulated sign-in. Error: `CONFIG_ERROR` when
no OAuth client is configured.

### `get_server_status`
No parameters. Returns `version, provider_mode, network_used, credentials{api_key_configured,
oauth_client_configured}, auth{authorized, scopes, can_read_account, can_create_playlists,
access_token_expires_at, token_file_permissions_ok, ...}, quota{units, search_calls, resets_at,
by_method, note}, cache{hits, misses, entries}, limits`. Never returns credential values.

## Resources

| URI | Content |
|---|---|
| `skill://video-to-playlist` | `skills/video-to-playlist/SKILL.md` |
| `skill://local-check` | `skills/local-check/SKILL.md` |

## Error codes

| Code | Meaning | Typical next action |
|---|---|---|
| `INVALID_INPUT` | parameter out of range / wrong format (`details.field`) | fix the field |
| `INVALID_VIDEO_REFERENCE` | not a YouTube URL/ID | pass a valid link |
| `INVALID_CHANNEL_REFERENCE` | not a channel URL/handle/ID (incl. `/c/` URLs) | use @handle or /channel/UC... |
| `VIDEO_NOT_FOUND` | deleted, private or non-existent | choose a public video |
| `CHANNEL_NOT_FOUND` | handle/ID did not resolve | check the handle |
| `QUOTA_BUDGET_EXCEEDED` | pre-flight rejection; **no API call made** | smaller request or wait for reset |
| `QUOTA_EXCEEDED` | YouTube reports quota exhausted | wait for midnight Pacific |
| `RATE_LIMITED` | rate limit after retries | wait and retry |
| `AUTH_REQUIRED` | not signed in | `auth_start` |
| `AUTH_EXPIRED` | token expired/revoked (deleted locally) | `auth_start` again (7-day Testing mode) |
| `INSUFFICIENT_SCOPE` | missing read or write permission | `auth_start(scopes="read_write")` |
| `AUTH_FAILED` | sign-in callback failed (state mismatch / rejected code) | `auth_start` again |
| `NO_CHANNEL` | account has no YouTube channel (`youtubeSignupRequired`) | create a channel |
| `CONFIRMATION_REQUIRED` | `confirmed` was not `true` | ask the user, then retry |
| `PROPOSAL_NOT_FOUND` / `PROPOSAL_CHANGED` / `PROPOSAL_EXPIRED` | gate rejected the proposal | propose again and re-confirm |
| `EMPTY_PROPOSAL` | nothing to create | relax constraints |
| `NOT_FOUND` / `FORBIDDEN` | YouTube refused a resource | try another resource |
| `NETWORK_ERROR` / `API_UNAVAILABLE` | transient failure after 2 retries | retry later |
| `CONFIG_ERROR` | API key / OAuth client missing or rejected | fix MCP client env config |
| `INTERNAL_ERROR` | unexpected bug (details only in stderr log) | run local-check, report |
