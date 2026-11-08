# Data Processors & Providers (§13.2)

| Provider | Enabled by | Data sent | Why |
|---|---|---|---|
| None (default) | `AI_PROVIDER=local`, `EMBEDDING_PROVIDER=local`, `RESEARCH_PROVIDERS=fixture` | Nothing leaves your infrastructure | Offline, private by default |
| OpenAI | `AI_PROVIDER=openai` / `EMBEDDING_PROVIDER=openai` + key | Topic title and angle, up to 4 redacted source excerpts (≤600 chars each), approved claim *subjects* and types, your feedback text. For embeddings: redacted 1,000-character chunks of included messages | Draft generation, semantic search |
| Anthropic (Claude) | `AI_PROVIDER=anthropic` + key | Same as OpenAI generation (no embeddings) | Draft generation |
| Google Gemini, Groq, OpenRouter | `AI_PROVIDER` or `AI_FALLBACK_PROVIDERS` + key | Same as OpenAI generation (no embeddings) | Draft generation (free tiers, see FREE_AI.md) |
| Ollama (your own machine) | `AI_PROVIDER=ollama` | Nothing leaves your infrastructure | Draft generation |
| Hacker News (Algolia) | `RESEARCH_PROVIDERS` includes `hackernews` | Search terms (pillar subjects) | Topic research |
| arXiv | `…arxiv` | Search terms | Topic research |
| Brave Search | `…brave` + key | Search terms | Topic research |
| Openverse | `IMAGE_PROVIDERS` includes `openverse` (default) | Short photo search terms from the topic | Real, openly licensed post photos |
| Pexels | `…pexels` + `PEXELS_API_KEY` | Short photo search terms from the topic | Real post photos |
| LinkedIn / Meta / X | Account connected | The approved post text you publish; OAuth tokens | Publishing (and metrics where allowed) |
| Job sources | Source enabled after terms review | Search terms only (never CV data) | Job discovery |
| Firebase Cloud Messaging | `FCM_*` set + device registered | Notification id, type, short title, resource id, deep link (no CV text, answers or tokens) | Push notifications |
| SMTP | `SMTP_HOST` set | Short label and a link | Email alerts |

These are never sent to any provider: whole conversation exports, messages flagged as credentials, uploaded CV files, cover letters, application answers, or verified facts. AI calls run through `ai/base.tracked_complete`, which records tokens and estimated cost and enforces the monthly budget.
