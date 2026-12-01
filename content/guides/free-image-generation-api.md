---
slug: free-image-generation-api
title: Free image generation API — verified listings
lede: A short list of tracker rows whose official pages say an image generation model can be used on a published free API credit, free model, or free allowance. Figures are copied from those official pages and from this tracker; nothing here is invented.
description: Verified free image generation API listings from this tracker, including Cloudflare FLUX, Zhipu CogView-3-Flash, BytePlus Seedream and others.
date_published: 2026-12-01
date_modified: 2026-12-01
related: free-video-generation-api, free-voice-api, official-vs-gateway-providers, how-to-use-free-openai-compatible-apis, best-free-llm-apis
---

## What does this page cover?

This page lists only providers in our catalogue whose official pages say an **image generation** model can be called through an API on a published free credit or a free model. Consumer web apps with no API, and language-model free tiers that do not mention image generation, are not listed here. The current set is also on the [Image model page](/models/image/), which is generated from the same data file.

These rows are tagged in the tracker. Image-only entries, if any, are kept out of the homepage LLM provider count. Snapshot date: {{list_updated}}.

## Which verified rows publish a free image generation API?

- **Cloudflare Workers AI** — Official free allocation of 10,000 Neurons per day (resets 00:00 UTC) is shared across Workers AI models, including the official image models `@cf/black-forest-labs/flux-1-schnell`, `@cf/black-forest-labs/flux-2-klein-4b`, `@cf/black-forest-labs/flux-2-klein-9b`, `@cf/black-forest-labs/flux-2-dev`, `@cf/leonardo/lucid-origin` and `@cf/leonardo/phoenix-1.0`. This site does not convert Neurons into an images-per-day figure. Label: **Free forever**. No card on the Workers Free plan, per official pricing.
- **Zhipu BigModel** — Official pricing lists **CogView-3-Flash** as a free image generation model. GLM-Image and CogView-4 are paid on the same page. Official OpenAI-compatible base URL: `https://open.bigmodel.cn/api/paas/v4`. Label: **Free forever**.
- **BytePlus ModelArk** — Official new-user trial includes **200 free images for Seedream**. The official activity page says the free quota does not expire, but is subject to change. Label: **Free credit**.
- **Agnes AI** — Official FAQs say core and full multimodal models, including image, are free indefinitely. Image requests use `/v1/images/generations` on `https://apihub.agnes-ai.com/v1`. Official model IDs are listed on the provider’s model pages; this site does not invent them. Label: **Free forever**. No card.
- **SiliconFlow** — Official pricing FAQ says you can start with **$1 in free credits**, with no minimum commitment, and that image models are billed from usage at the rates on [siliconflow.com/pricing](https://www.siliconflow.com/pricing). No permanently free image model is published on siliconflow.com. Label: **Free credit**.
- **NFlashX** — Official README lists **nflashx-vision-1.0-flash** at `/v1/images/generations` ($0.01 per image), payable from the **$1 welcome credit** (first 100 accounts, capped per network). Label: **Free credit**. No card.

Check each row in the [provider list](/) (use the Image APIs filter) or on the [Image model page](/models/image/) for the recorded allowance, compatibility flag, and last-updated date.

## What did we not list?

Official pages checked for this snapshot did not show a current free image-generation API quota on the Gemini API free tier, Together AI (the earlier FLUX.1-schnell-Free promotion is no longer on the current official pricing page), or Hugging Face Inference Providers (official free monthly credits have ended). Paid-only image APIs are omitted.

If a figure has changed, trust the official page and [email a public link](/contact). We do not invent quotas or endpoints.
