---
title: "New: AI Labs - Model routing on Azure AI Gateway (hands-on)"
date: 2026-12-12 12:00 -0500
categories: [AI Labs, Architecture, GenAI, LLM]
tags: [ai-gateway, azure, foundry, llm, routing, governance]
author: gowda
pin: true
---

> **AI Labs is live.** Hands-on labs where every model, tool and agent call goes through one governed gateway. Start with [Lab 1a: Model router]({{ '/ailabs/lab1/' | relative_url }}), or browse [all labs]({{ '/ailabs/' | relative_url }}).
{: .prompt-tip }

## What the lab covers

One Azure AI Gateway endpoint fronts three small Microsoft Foundry models (gpt-5-nano, gpt-5-mini, gpt-5.4-nano). Every call names an alias, and the gateway decides which model serves it. The use case is **Waterdown Mutual**, a fictional insurer with fully synthetic data.

| Experiment | What changed | What I observed |
|---|---|---|
| One alias per model | `fast`, `careful`, `summarize` | Each alias served its own model |
| Round robin | Equal priority and weight | 9 calls split 3 / 3 / 3 |
| Priority | gpt-5-mini at priority 0 | 9 of 9 served by gpt-5-mini |
| Weighted split | Weights 3 : 1 | 8 calls split 6 : 2 |
| Header condition | CEL `when` on a request header | Premium callers went to gpt-5-mini |
| Session affinity | Key on a `session-id` header | Each session stuck to one model |
| Auto selection | Foundry Model Router, Balanced / Cost / Quality | Cost picked nano and ran out of tokens on reasoning; Quality picked mini and solved the hard prompt |
| Failover | Not run yet | Needs failure rules; priority alone is not resilience |

## Takeaways

- Routing is driven by aliases, conditions, priority and weight, observable in the `x-ms-served-model` response header.
- Conditions can read headers and token claims, but not the prompt.
- The cheapest model is not always cheapest: reasoning tokens count as output and can exhaust the budget.
- Key auth is off by default; callers use Entra tokens and a data-plane role.

## Next

MCP tool router, agent router, then a governance baseline and Terraform.

**[Open the lab and the router explorer →]({{ '/ailabs/lab1/' | relative_url }})**
