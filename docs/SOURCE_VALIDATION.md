# External API Validation Checklist

PRD §0.1 rule 9: platform facts that may have changed must be **verified before enabling**. All social capability flags (`LINKEDIN_ENABLED`, `FACEBOOK_ENABLED`, `X_ENABLED`) default to `false`, and `INTEGRATIONS_MODE=sandbox` runs the real adapter code against a simulator.

The adapters were written against documentation as understood at build time. Nothing below has been verified against live APIs in this environment.

## LinkedIn

- [ ] Developer app approved for **Share on LinkedIn** (`w_member_social`) and **Sign In with LinkedIn using OpenID Connect** (`openid profile`).
- [ ] The current `LinkedIn-Version` header value is still supported (`LINKEDIN_API_VERSION`, default `202510`); `/rest/posts` request shape unchanged.
- [ ] `x-restli-id` header still returns the post URN; the author-finder (`q=author`) is available for reconciliation with member tokens.
- [ ] Token lifetime (≈60 days) and refresh-token availability for the product tier.
- [ ] Whether member post analytics are accessible. RolePilot assumes **not**, and metrics collection is disabled.
- [ ] Redirect URI registered: `{API_BASE_URL}/api/v1/integrations/linkedin/callback`.
- [ ] Images API (`POST /rest/images?action=initializeUpload`, `PUT` upload, `content.media.id` on the post) available with `w_member_social`.

## Meta (Facebook Pages)

- [ ] App review approved for `pages_show_list`, `pages_manage_posts`, `pages_read_engagement`.
- [ ] Current Graph API version (`META_GRAPH_VERSION`, default `v23.0`); `/{page-id}/feed` and `/{page-id}/posts` semantics.
- [ ] Page tasks required to post (`CREATE_CONTENT`/`MANAGE`); long-lived Page token behavior.
- [ ] Confirm personal-profile publishing is **not** permitted. It stays on manual copy.
- [ ] Photo posts via `POST /{page-id}/photos` (`url` + `message`) with `pages_manage_posts`.

## X

- [ ] Current pricing tier includes `POST /2/tweets` write access and `GET /2/users/:id/tweets` (used for reconciliation).
- [ ] Monthly write quotas and per-15-minute limits; `retry-after` / `x-rate-limit-reset` headers.
- [ ] OAuth 2.0 PKCE confidential vs. public client; `offline.access` refresh-token lifetime.
- [ ] Thread replies via `reply.in_reply_to_tweet_id` still supported.
- [ ] `POST /2/media/upload` and the `media.write` scope are available on your plan (requested at connect; accounts connected before photos existed must reconnect).

## AI and research providers

- [ ] OpenAI / Anthropic data-usage terms and retention for API traffic; model names and prices in `app/ai/base.py::PRICING_PER_MTOK`.
- [ ] Hacker News Algolia API and arXiv API usage terms (arXiv: ≤1 request per 3 s, enforced in code).
- [ ] Brave Search API plan terms before enabling `brave`.
- [ ] Openverse API terms and anonymous rate limits; each photo's licence is shown and credited. Pexels API terms if `PEXELS_API_KEY` is set.

## Job sources

See [JOB_SOURCE_COMPLIANCE.md](JOB_SOURCE_COMPLIANCE.md). Record each review in-app before enabling.

## Re-verification cadence

Re-check before going to production, then quarterly, and whenever a provider announces API or terms changes. Record the date and reviewer in this file and in the in-app source review notes.
