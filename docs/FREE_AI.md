# Free AI providers

RolePilot works with no AI at all (`AI_PROVIDER=local` uses built-in templates). To get better drafts at no cost, use one or more of these free options.

| Provider | Free tier | Get a key | Data note |
|---|---|---|---|
| Google Gemini | Free tier with per-minute and per-day limits | aistudio.google.com → **Get API key** | On the free tier, Google may use prompts to improve its products |
| Groq | Free tier with per-minute and per-day limits | console.groq.com → **API Keys** | Check Groq's current data policy |
| OpenRouter | Models ending in `:free`, with a daily request cap | openrouter.ai → **Keys** | Some free models' hosts log prompts. Check the privacy settings |
| Ollama | Completely free. It runs on your own PC | ollama.com → download, then `ollama pull llama3.2` | Nothing leaves your computer |

Free-tier limits and model names change over time. Check each provider's limits page.

## Configure

```
AI_PROVIDER=gemini
AI_FALLBACK_PROVIDERS=groq,openrouter
GEMINI_API_KEY=...
GROQ_API_KEY=...
OPENROUTER_API_KEY=...
```

Then recreate the backend containers: `docker compose up -d --force-recreate api worker beat`.

## How fallback works

RolePilot calls `AI_PROVIDER` first. If it returns a quota or rate-limit error (HTTP 429), a server error, or a timeout, RolePilot tries each provider in `AI_FALLBACK_PROVIDERS` in order. If all of them fail, the draft is written with the built-in templates, so generation never stops.

Each attempt is recorded in AI usage, along with which provider answered. Providers without a key are skipped.

Use one account per provider. Creating several accounts on the same service to get around its free limits breaks those services' terms and can get every account banned. Spread the load across different providers instead.

## Ollama with Docker

1. Install Ollama from ollama.com. It runs in the background on port 11434.
2. Pull a model: `ollama pull llama3.2` (about 2 GB). With 16 GB or more of RAM, `llama3.1:8b` gives better drafts.
3. Set `AI_PROVIDER=ollama` (or add `ollama` to the fallbacks). The default `OLLAMA_BASE_URL` already points from the containers to your PC.

## Embeddings

Search embeddings stay on `EMBEDDING_PROVIDER=local`, which is free and offline. Only `openai` is supported as an external embedding provider.
