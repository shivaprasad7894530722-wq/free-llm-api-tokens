---
slug: free-video-generation-api
title: Free video generation API — verified listings
lede: A short list of tracker rows whose official pages say a video generation model can be used on a published free API credit, free model, or free allowance. Figures are copied from those official pages and from this tracker; nothing here is invented.
description: Verified free video generation API listings from this tracker, including BytePlus Seedance, Zhipu CogVideoX-Flash and Agnes AI video models.
date_published: 2026-12-01
date_modified: 2026-12-01
related: free-image-generation-api, free-voice-api, official-vs-gateway-providers, relay-gateway-risks, how-to-use-free-openai-compatible-apis, best-free-llm-apis
---

## What does this page cover?

This page lists only providers in our catalogue whose official pages say a **video generation** model can be called through an API on a published free credit or a free model. Consumer web apps with no API, and language-model free tiers that do not mention video, are not listed here. The current set is also on the [Video model page](/models/video/), which is generated from the same data file. Related: [free image generation APIs](/guides/free-image-generation-api) and [free voice APIs](/guides/free-voice-api).

These rows are tagged in the tracker. Video-only entries, if any, are kept out of the homepage LLM provider count. Snapshot date: {{list_updated}}.

## Which verified rows publish a free video generation API?

- **BytePlus ModelArk** — Official new-user trial: up to 2 million video tokens for ByteDance Seedance 1.0 (model IDs `seedance-1-0-pro-250528` and `seedance-1-0-pro-fast-251015` on the official model list). The official activity page says the free quota does not expire, but is subject to change. OpenAI-compatible chat is documented at `https://ark.ap-southeast.bytepluses.com/api/v3`; video uses the `contents/generations/tasks` API on the same host. Label: **Free credit**.
- **Zhipu BigModel** — Official pricing lists **CogVideoX-Flash** as a free video generation model (text-to-video and image-to-video). CogVideoX-3 and CogVideoX-2 are paid. Official OpenAI-compatible base URL: `https://open.bigmodel.cn/api/paas/v4`. Tokens/day: **Not published**. Label: **Free forever**.
- **Agnes AI** — Official FAQs say core and full multimodal models, including video, are free indefinitely. Video requests use `/v1/videos` on `https://apihub.agnes-ai.com/v1`. Official model IDs are listed on the provider’s model pages; this site does not invent them. Label: **Free forever**. No card.

Check each row in the [provider list](/) (use the Video APIs filter) or on the [Video model page](/models/video/) for the recorded allowance, compatibility flag, and last-updated date.

## What did we not list?

NFlashX Motion 1.0 is documented on the official README as coming soon, so it is not listed as a current free video API. Official pages checked for this snapshot did not show a current free API credit usable for video generation on Kling’s developer API, MiniMax Hailuo / H3, Alibaba Wan (new-user video seconds have been taken down for new accounts), Vidu, Google Veo / Gemini Omni Flash, OpenAI Sora, Runway, Luma, or the standard AWS and Google Cloud trial credits. “Anthropic-compatible” or image-only free tiers were not treated as a free video API.

If a figure has changed, trust the official page and [email a public link](/contact). We do not invent quotas or endpoints, and we do not update a quota from an unofficial screenshot.
