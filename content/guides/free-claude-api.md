---
slug: free-claude-api
title: Free Claude API — verified listings
lede: A short list of tracker rows whose official pages say Claude models can be used on a free API credit, free tier, or free allowance included with a paid plan. Figures are copied from those official pages and from this tracker; nothing here is invented.
description: Verified free Claude API listings from this tracker, including official Anthropic subscriber credits and gateways that publish a free allowance usable on Claude.
date_published: 2026-12-01
date_modified: 2026-12-01
related: official-vs-gateway-providers, relay-gateway-risks, how-to-use-free-openai-compatible-apis, gemini-api, best-free-llm-apis
---

## What does “free Claude API” mean on this site?

This page covers only providers in our catalogue whose official pages say [Claude](/models/claude/) models can be called through an API on a published free credit, a renewing free allowance, or credits included with a paid plan. Chat apps, Claude Code subscriptions, and endpoints that are merely Anthropic-compatible while serving other models are not listed here. The current set of rows that name Claude is also on the [Claude model page](/models/claude/), which is generated from the same data file.

Snapshot date: {{list_updated}}.

## Does Anthropic offer a free Claude API tier?

No general free tier is published. Official Anthropic pricing, as recorded in the **Anthropic API** row, says the Claude API has no free tier or self-serve trial, and that new accounts do not include free credits. The same official pages say Claude Max, Ultra and Team plans include monthly API credits of $100, $200, and up to $500 (pooled) respectively, claimable for the Claude API after 7 days on the plan. That offer is labelled **Free with paid plan**. Official OpenAI SDK compatibility is documented at `https://api.anthropic.com/v1/`.

Confirm the current wording on [Anthropic’s pricing page](https://platform.claude.com/docs/en/about-claude/pricing) and the official subscriber-credits article before you rely on a figure.

## Which other verified rows publish free Claude API access?

The following rows were checked against official pages and added or updated in this snapshot. Each is a gateway unless noted. Tokens per day are **Not published** unless the tracker shows a number.

- **SilvR AI** — Official free plan: a $3.5 allowance every day, spendable on any listed model, including Claude. No card. OpenAI-compatible base URL: `https://api.silvrai.net/v1`. Label: **Free forever**.
- **LLMsRelay** — Official trial: $1 of usage after email confirmation, plus up to $5 more promotional usage for Telegram and the official channel. Official pages say that usage covers Claude models on a Basic key (Opus, Sonnet, Haiku). OpenAI-compatible base URL: `https://api.llmsrelay.com/v1`. Anthropic-compatible base URL: `https://api.llmsrelay.com`. Label: **Free credit**.

Other catalogue rows already named Claude on official pages before this snapshot, including Lightning AI Model APIs, Boundless API, One AI API Key, and FreeModel. Check each row in the [provider list](/) or on the [Claude model page](/models/claude/) for the recorded allowance, compatibility flag, and last-updated date. Do not assume a free credit can be spent on Claude unless that provider’s official page says so.

## What about AWS, Google Cloud, or other cloud trials?

This tracker adds a cloud trial only when official pages say the free credit can be used on Claude. The official AWS and Google Cloud pages checked for this snapshot do not state that standard free-trial or Free Tier credits cover Claude, so those clouds are not listed here as a free Claude API.

## How should I use these APIs?

Copy the base URL exactly as recorded in the tracker, store the key in an environment variable, and take model ids from the provider’s official docs. Compatibility can be OpenAI-style, Anthropic-style, or both; the row tells you which is recorded. See [How to use free OpenAI-compatible APIs](/guides/how-to-use-free-openai-compatible-apis) and [Official providers vs gateways](/guides/official-vs-gateway-providers). Several of the Claude rows are gateways or relays; read [Relay and gateway risks](/guides/relay-gateway-risks) and the operator’s terms before sending private data.

If a figure has changed, trust the official page and [email a public link](/contact). We do not invent quotas or endpoints, and we do not update a quota from an unofficial screenshot.
