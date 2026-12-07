---
slug: free-voice-api
title: Free voice API — TTS and speech-to-text listings
lede: A short list of tracker rows whose official pages say a text-to-speech, speech-to-text or related voice model can be used on a published free API credit, free plan, or free allowance. Figures are copied from those official pages and from this tracker; nothing here is invented.
description: Verified free speech API listings from this tracker, including Groq Whisper, Cloudflare audio models, Deepgram, ElevenLabs, Scaleway transcription, Cartesia, and HeyGen Voice Turbo.
date_published: 2026-12-01
date_modified: 2026-12-07
related: free-image-generation-api, free-video-generation-api, official-vs-gateway-providers, how-to-use-free-openai-compatible-apis, best-free-llm-apis
---

## What does this page cover?

This page lists only providers in our catalogue whose official pages say a **voice** API (text-to-speech, speech-to-text, or, where officially included, voice cloning) can be called on a published free credit, free plan, or free allowance. Consumer apps with no API, and paid-only speech APIs, are not listed here. The current set is also on the [Voice model page](/models/voice/), which is generated from the same data file.

These rows are tagged in the tracker. Voice-only entries are kept out of the homepage LLM provider count. Snapshot date: {{list_updated}}.

## Which verified rows publish a free voice API?

- **Groq** — Official Speech to Text docs list **whisper-large-v3** and **whisper-large-v3-turbo**, with OpenAI-compatible endpoints at `https://api.groq.com/openai/v1/audio/transcriptions` and `/audio/translations`. The same page states a **25 MB** maximum file size on the free tier (100 MB on the Developer tier). Label follows the Groq row in the tracker (**not published** as a free-type label when official pages do not classify the plan that way). No card, per the existing Groq entry.
- **Cloudflare Workers AI** — Official audio models on the pricing table (including `@cf/openai/whisper`, `@cf/openai/whisper-large-v3-turbo`, `@cf/myshell-ai/melotts`, `@cf/deepgram/aura-1`, `@cf/deepgram/aura-2-en`, `@cf/deepgram/aura-2-es`, `@cf/deepgram/nova-3` and `@cf/deepgram/flux`) share the **10,000 Neurons per day** free allocation, which resets at 00:00 UTC. This site does not convert Neurons into minutes per day. Label: **Free forever**.
- **Scaleway Generative APIs** — Official serverless free tier includes **1,000,000 tokens** and **60 minutes of audio transcription** for models billed by audio minutes. Official FAQ examples include `whisper-large-v3`. Usage beyond the free tier is billed. Label: **Free credit**.
- **Deepgram** — Official pricing: **$200 credit**, no credit card required, no expiration (“No minimums. No expiration.”), then pay-as-you-go. The official page says the credit covers speech-to-text, text-to-speech, voice agents and audio intelligence. Official API host: `https://api.deepgram.com`. Label: **Free credit**.
- **ElevenLabs (ElevenAPI)** — Official Free plan includes **10,000 characters** on Eleven v4, v3 and Multilingual v2, **20,000 characters** on Turbo-class models, **4.5 hours** of Scribe batch, and **2.5 hours** of realtime. Voice Library voices cannot be used through the API on Free. Official API host: `https://api.elevenlabs.io`. Instant or professional clones in your own library can be referenced by voice ID, per official FAQ. Label: **Free forever**.
- **Cartesia** — Official Free plan: **20,000 credits a month** for text to speech and speech to text, plus **$1** for voice agents. Official FAQ states commercial use needs a paid plan, from $5 a month. Label: **Free forever**.
- **HeyGen Voice Turbo** — Official blog dated 5 Dec 2026: the **first three** text-to-speech generations are free. No credit card. Official page states that when free capacity is full, requests return HTTP 429. Label: **Free credit**.

Check each row in the [provider list](/) (use the Voice APIs filter) or on the [Voice model page](/models/voice/) for the recorded allowance, compatibility flag, and last-updated date.

## What did we not list?

Official pages checked for this snapshot did not show a current free voice API on MiniMax speech (ASR and TTS are listed at paid rates, with no published free allowance) or on Zhipu BigModel’s GLM-TTS, GLM-TTS-Clone and GLM-ASR models (paid on the official pricing table). Paid-only speech APIs are omitted.

If a figure has changed, trust the official page and [email a public link](/contact). We do not invent quotas or endpoints.
