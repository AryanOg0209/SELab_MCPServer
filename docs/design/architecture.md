# YT-MCP architecture and design

Stage 2 design document. Traces to SRS v1.4 (Figure 2.1, B1-B3) and ADR-0001 ... ADR-0007.
Diagrams are Mermaid (rendered by GitHub and Obsidian).

## 1. Layered architecture (refines SRS Figure 2.1)

The AI client only picks tools; every deterministic decision (validation, ranking, selection,
confirmation, quota) is made inside the server.

```mermaid
flowchart TB
    L[Learner] --> C[AI client<br/>Claude Desktop / Claude Code]
    C -- "JSON-RPC over stdio" --> A

    subgraph S[YT-MCP server - local process]
        A["MCP adapter - server.py<br/>tool schemas, validation.py, error envelopes, skill resources"]
        subgraph CORE[Core services - services/]
            D[discovery.py<br/>FR-1, FR-2, details]
            R[recommend.py<br/>FR-3]
            AN[analysis.py<br/>FR-4]
            P[playlist.py<br/>FR-5 solver + confirmation gate]
            SIG[signals.py<br/>likes, subscriptions, playlists]
            TXT[text.py + similarity.py<br/>TF-IDF, cosine, weighted scoring]
        end
        Q[quota.py<br/>QuotaLedger + QuotaPlan]
        AU[auth/<br/>GoogleOAuth or ReplayAuth, TokenStore]
        CP[provider/cached.py<br/>CachingProvider]
        IF{{YouTubeProvider interface<br/>provider/base.py}}
        LP[provider/live.py<br/>LiveProvider]
        RP[provider/replay.py<br/>ReplayProvider]
        DB[(SQLite<br/>cache, quota ledger, proposals)]
        TK[(oauth_token.json<br/>mode 0600)]
    end

    A --> D & R & AN & P
    R --> SIG
    AN --> SIG
    D & R & P --> TXT
    D & R & AN & P -- "require(plan) before any call" --> Q
    D & SIG & P --> CP
    CP --> IF
    IF --> LP & RP
    CP --> DB
    Q --> DB
    P --> DB
    LP -- "Meter.record()" --> Q
    RP -- "Meter.record()" --> Q
    LP -- HTTPS --> YT[(YouTube Data API v3)]
    AU -- HTTPS --> G[(Google OAuth 2.0)]
    AU --> TK
    LP --> AU
```

| Layer | Module(s) | Responsibility | Requirements |
|---|---|---|---|
| MCP adapter | `server.py`, `validation.py`, `errors.py` | 9 tools + 2 resources, input validation, `{ok, error{code,message,next_action}}`, `isError` | SRS 3.1, 3.3, FR-8, NFR-6 |
| Core services | `services/*.py` | ranking, recommendations, analysis, playlist solver, confirmation gate | FR-1..FR-5 |
| Quota | `quota.py` | two-bucket ledger, worst-case pre-flight | FR-7.2, TQ-6 |
| Auth | `auth/` | loopback + PKCE OAuth, scope checks, refresh, revoke | FR-6, NFR-5, NFR-7 |
| Provider | `provider/` | isolates API calls; live vs replay; caching/batching | FR-7.1, FR-7.3, NFR-1, NFR-2 |
| Persistence | `storage.py` | SQLite tables (section 5) | FR-7, FR-5.4 |
| Ops | `logging_setup.py`, `config.py` | stderr-only redacted logs; env configuration | SRS 3.4, NFR-5 |

## 2. Class diagram (UML)

```mermaid
classDiagram
    direction LR
    class YouTubeProvider {
        <<interface>>
        +mode: str
        +get_videos(ids) List~Video~
        +search_videos(query, max, lang) List~str~
        +search_channels(query, max) List~str~
        +get_channels(ids) List~Channel~
        +resolve_channel(ref) str
        +get_playlist_items(id, max, personal) List~PlaylistItem~
        +get_liked_videos(max) List~Video~
        +get_subscriptions(max) List~Subscription~
        +get_my_playlists(max) List~Playlist~
        +get_my_channel_id() str
        +insert_playlist(title, desc, privacy) str
        +insert_playlist_item(pid, vid, pos)
    }
    class LiveProvider {
        -http: httpx.Client
        -auth
        -meter: Meter
        -_request(method, ...) dict
    }
    class ReplayProvider {
        -fixtures
        +faults
        +created
    }
    class CachingProvider {
        -inner: YouTubeProvider
        -storage: Storage
        +stats() dict
    }
    class Meter {
        <<interface>>
        +record(method, count)
        +mark_exhausted()
    }
    class QuotaLedger {
        +require(plan) dict
        +record(method, count)
        +remaining() dict
        +summary() dict
    }
    class QuotaPlan {
        +calls: Counter
        +add(method, n) QuotaPlan
        +cost(settings) dict
    }
    class GoogleOAuth {
        +start(scopes) dict
        +require(write)
        +access_token(write) str
        +refresh() dict
        +revoke() dict
    }
    class ReplayAuth
    class TokenStore {
        +load() dict
        +save(token)
        +delete() bool
    }
    class Storage {
        +cache_get(key)
        +cache_put(key, kind, value, ttl)
        +transaction()
    }
    class AppContext {
        +settings: Settings
        +provider: CachingProvider
        +ledger: QuotaLedger
        +auth
        +storage: Storage
        +clock()
    }
    class Video {
        +id; title; description; tags
        +category_id; duration_seconds
        +language; is_available
    }
    class Channel {
        +id; title; description; keywords
        +topic_categories; subscriber_count
    }

    YouTubeProvider <|.. LiveProvider
    YouTubeProvider <|.. ReplayProvider
    YouTubeProvider <|.. CachingProvider
    CachingProvider o-- YouTubeProvider : wraps
    LiveProvider --> Meter
    ReplayProvider --> Meter
    Meter <|.. LedgerMeter
    LedgerMeter --> QuotaLedger
    QuotaLedger ..> QuotaPlan
    QuotaLedger --> Storage
    CachingProvider --> Storage
    GoogleOAuth --> TokenStore
    LiveProvider --> GoogleOAuth
    AppContext --> CachingProvider
    AppContext --> QuotaLedger
    AppContext --> Storage
    YouTubeProvider ..> Video
    YouTubeProvider ..> Channel
```

Service functions (`discovery.find_similar_videos`, `playlist.create_playlist`, ...) are plain
functions taking `AppContext`; this keeps them easy to test with injected replay providers.

## 3. Sequence diagrams

### 3.1 FR-1 find_similar_videos

```mermaid
sequenceDiagram
    autonumber
    participant C as AI client
    participant A as MCP adapter
    participant D as discovery
    participant Q as QuotaLedger
    participant P as CachingProvider
    participant Y as YouTube API
    C->>A: tools/call find_similar_videos(video)
    A->>A: parse_video_ref (FR-1.1) / range checks
    A->>D: find_similar_videos(id, n, pool)
    D->>Q: require(plan: videos.list x2, search.list x1)
    Q-->>D: ok (or QUOTA_BUDGET_EXCEEDED, no API call)
    D->>P: get_videos([id])
    P->>Y: videos.list (cache miss only)
    D->>D: build_search_query(title, tags) - plain tokens only
    D->>P: search_videos(query, pool)
    D->>P: get_videos(candidates) (batched by 50)
    D->>D: drop source, duplicates, unavailable (FR-1.2)
    D->>D: rank_videos: TF-IDF cosine + tags + category + duration (FR-1.3)
    D-->>A: results + why_similar + score_label
    A-->>C: {ok: true, results...}
```

### 3.2 FR-5 propose -> confirm -> create (refines SRS Figure B1)

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as AI client
    participant A as MCP adapter
    participant PL as playlist service
    participant Q as QuotaLedger
    participant DB as SQLite
    participant P as Provider
    U->>C: "2 h on python decorators, nothing over 20 min"
    C->>A: propose_playlist(topic, 120, 20)
    A->>PL: validated arguments
    PL->>Q: require(search + videos.list)
    PL->>P: search_videos / get_videos
    PL->>PL: filter + relevance + greedy fill (<= 120 min)
    PL->>DB: INSERT proposal(id, content, sha256, expires_at)
    PL-->>C: preview (videos, total, privacy, language, unmet)
    C->>U: show preview, ask "create? yes/no"
    U-->>C: yes
    C->>A: create_playlist(id, hash, confirmed=true)
    A->>PL: StrictBool + id/hash format checks
    PL->>DB: load proposal, verify hash, expiry, status
    PL->>PL: auth.require(write) (FR-5.5)
    PL->>Q: require(channels.list + playlists.insert + N x playlistItems.insert)
    PL->>P: get_my_channel_id (FR-6.2)
    PL->>DB: status = creating
    PL->>P: insert_playlist(title, desc+marker, private)
    PL->>DB: save playlist_id
    loop each video
        PL->>P: insert_playlist_item
        PL->>DB: item state inserted | failed | skipped
    end
    PL->>DB: status = created | partially_created
    PL-->>C: report (added, failed, playlist URL, analysis)
```

## 4. Proposal state machine (refines SRS Figure B3)

```mermaid
stateDiagram-v2
    [*] --> proposed: propose_playlist
    proposed --> expired: now > expires_at (checked on create)
    proposed --> proposed: create rejected (no confirmation / hash mismatch / auth / quota)
    proposed --> creating: confirmed + all checks pass
    creating --> created: all inserts succeed
    creating --> partially_created: some inserts fail or stop on quota
    partially_created --> creating: retry same proposal (same playlist)
    creating --> creating: crash recovery via description marker
    created --> created: retry returns existing playlist (no duplicate)
    expired --> [*]
    created --> [*]
```

"Previewed" and "Rejected/Cancelled" from Figure B3 happen in the AI client: the server
returns the preview (`proposed`) and a user "no" simply means `create_playlist` is never
called; the proposal then expires.

## 5. ER diagram (SQLite schema, `storage.py`)

```mermaid
erDiagram
    PROPOSALS ||--|{ PROPOSAL_ITEMS : contains
    PROPOSALS {
        TEXT proposal_id PK "128-bit random hex"
        TEXT content_json "title, privacy, topic, constraints, videos"
        TEXT content_hash "SHA-256 of canonical JSON"
        TEXT status "proposed|creating|created|partially_created|expired"
        REAL created_at
        REAL expires_at
        TEXT playlist_id "set after playlists.insert"
        REAL updated_at
    }
    PROPOSAL_ITEMS {
        TEXT proposal_id FK
        INTEGER position PK
        TEXT video_id
        TEXT state "pending|inserted|failed|skipped"
        TEXT error_code
    }
    QUOTA_EVENTS {
        INTEGER id PK
        TEXT quota_day "YYYY-MM-DD Pacific"
        TEXT mode "live|replay"
        TEXT method "e.g. videos.list"
        INTEGER units
        INTEGER search_calls
        REAL created_at
    }
    QUOTA_FLAGS {
        TEXT quota_day PK
        TEXT mode PK
        INTEGER exhausted
    }
    CACHE_ENTRIES {
        TEXT cache_key PK "mode:kind:key"
        TEXT kind "video|channel|search|uploads"
        TEXT value_json
        REAL fetched_at
        REAL expires_at "<= fetched_at + 30 days"
    }
```

Tokens are deliberately **not** in this database (separate 0600 file, `auth/tokens.py`).

## 6. Domain model (analysis classes)

```mermaid
erDiagram
    CHANNEL ||--o{ VIDEO : uploads
    USER ||--o{ LIKE : gives
    USER ||--o{ SUBSCRIPTION : has
    USER ||--o{ PLAYLIST : owns
    PLAYLIST ||--o{ PLAYLIST_ITEM : contains
    VIDEO ||--o{ PLAYLIST_ITEM : "appears in"
    VIDEO ||--o{ LIKE : receives
    CHANNEL ||--o{ SUBSCRIPTION : "subscribed via"
    VIDEO { string id string title string description list tags string category_id int duration_seconds string language }
    CHANNEL { string id string title string description string keywords list topics int subscriber_count_nullable }
    SUBSCRIPTION { string channel_id datetime subscribed_at }
    PLAYLIST_ITEM { string video_id datetime added_at int position }
    LIKE { string video_id "no timestamp available" }
```

## 7. Deployment

```mermaid
flowchart LR
    subgraph Laptop[User machine - Windows / macOS / Linux]
        CL[MCP client] -- "spawns: python -m yt_mcp<br/>stdin/stdout" --> SV[YT-MCP process]
        SV --> F[(~/.yt-mcp/<br/>yt_mcp.sqlite3<br/>oauth_token.json)]
        BR[Browser] -- "loopback redirect<br/>127.0.0.1:random" --> SV
    end
    SV -- HTTPS --> YT[YouTube Data API v3]
    SV -- HTTPS --> GO[accounts.google.com / oauth2.googleapis.com]
```

Configuration comes from environment variables set in the MCP client config
(`YT_MCP_MODE`, `YT_MCP_API_KEY`, `YT_MCP_CLIENT_SECRETS`, ...); see `README.md`.

## 8. Error handling strategy

| Source | Mapping | Retry |
|---|---|---|
| Invalid input | `INVALID_INPUT`, `INVALID_VIDEO_REFERENCE`, `INVALID_CHANNEL_REFERENCE` | no |
| Budget | `QUOTA_BUDGET_EXCEEDED` (pre-flight, no API call) | no |
| YouTube | `QUOTA_EXCEEDED`, `RATE_LIMITED`*, `NOT_FOUND`, `FORBIDDEN`, `NO_CHANNEL`, `INSUFFICIENT_SCOPE`, `AUTH_EXPIRED`, `API_UNAVAILABLE`* | * transient: max 2 retries, 10 s timeout |
| Network | `NETWORK_ERROR` | max 2 retries |
| Auth | `AUTH_REQUIRED`, `AUTH_EXPIRED` (token deleted), `CONFIG_ERROR` | 1 refresh on 401 |
| Gate | `CONFIRMATION_REQUIRED`, `PROPOSAL_NOT_FOUND`, `PROPOSAL_CHANGED`, `PROPOSAL_EXPIRED`, `EMPTY_PROPOSAL` | no |
| Bug | `INTERNAL_ERROR` (details only in stderr log) | no |
