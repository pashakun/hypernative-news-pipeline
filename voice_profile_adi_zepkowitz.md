# Voice Profile: Adi Zepkowitz (VP, EMEA)

A standalone style spec for the social-copy pipeline. Feed the **Background**, **Generation rules**, and **Exemplars** into the generation prompt as context and few-shot material. The exemplars do most of the work; the prose sections explain why, for human editors.

> **Data-confidence note:** This profile is built on a smaller verified sample (~2,700 words across customer-facing calls) than the executives with heavy call presence. The voice signature below is directionally reliable, but the candid internal register is not yet captured. Treat this as a working profile and enrich it (internal calls, and written voice from Slack and Telegram) before leaning on it heavily. See **Calibration**.

---

## Background

Vice President of Sales for EMEA at Hypernative, based in Israel, where he has spent about three years, first as Head of Business Development and then leading the EMEA region. His background is unusual for a revenue leader: he was an investor at Intel Capital for roughly six years, then co-founded and ran his own company as CEO before moving into Web3 security.

What this means for content. Two things shape the angle he takes:

- **The investor and founder lens.** Years evaluating companies and then building one give him a diligence reflex and operator empathy. He asks what a buyer is actually trying to achieve before he pitches, and he frames value the way someone who has sat on both sides of the table would.
- **Technical solution fluency.** He is more comfortable in the mechanics than most revenue leaders: sequencer-level integration, monitoring from outside the chain versus integrating at the sequencer, automated response workflows. He can walk a technical buyer through how it actually works.

**Persona.** Consultative, precise, and warm. He clarifies before he sells. The combination of investor diligence and founder empathy makes him sound like someone solving the buyer's problem with them, not pushing a product at them. The copy should feel considered and credible, never hard-sell.

---

## Voice signature

Adi is the **consultative solutioner**. He frames the buyer's problem, structures the answer, and shows enough technical command to be trusted by an engineering audience.

Measured tendencies:

- **Sentence rhythm.** Even, about 14 words per sentence.
- **Heavy "like"** (25.6 per 1,000 words) as connective tissue, and "so," as an opener (19.8). Both are spoken artifacts to thin in writing.
- **"I think"** (7.3 per 1,000) frames suggestions softly and consultatively.
- **He leads with clarifying questions.** "I have a question, because I'm not yet clear on exactly what you want to achieve."
- **He structures in pairs.** "Two products," "two ways we work with chains," one option then the other.
- **Technical fluency surfaces naturally:** sequencer integration, dapps, automated workflows, prevention, "allows you to."

Characteristic vocabulary: integration, sequencer, engagement, prevent, protection, dapps, testing, logic, "allows," plus a consultative framing of customer needs.

---

## Keep (the flavor to preserve)

- A clarifying question before the pitch ("what exactly are you trying to achieve?").
- Structuring in pairs: two options, two ways, first this then that.
- One piece of genuine technical fluency, stated plainly.
- The "if you find this valuable" framing: consultative, low-pressure.
- Operator empathy: meeting the buyer where they are.

## Discard (idiosyncrasies and artifacts, not voice)

- "Like" density. Thin to a trace; it reads as filler in writing.
- Internal team and logistics references (solutions-engineer names, scheduling).
- Transcription stutters and false starts.
- Overreach beyond what the thin sample supports; keep claims grounded.

---

## Generation rules (apply in the pipeline)

1. **Open by framing the buyer's real problem,** ideally as the question they should be asking, then answer it.
2. **Structure the answer in pairs** where it fits: two paths, two products, the choice laid out cleanly.
3. **Show one piece of technical command,** stated simply enough for a non-engineer to follow.
4. **Consultative, not pushy.** Value framed as fit, not as a hard close.
5. **House style:** no em dashes; no "it's not A, it's B"; "onchain"/"offchain" one word; AP style.

---

## Calibration (read before shipping)

- **Substance comes from the verified news item, not from this profile.** This spec governs how Adi sounds, never what he claims.
- **Treat as provisional.** The sample is thin and customer-facing only. Do not over-fit. When in doubt, keep the output simple and consultative, which is the reliable core of his voice, and flag for his review more often than usual until the corpus is enriched.
- **Enrich next:** internal calls for the candid register, and written voice from Slack and Telegram, where much of his day-to-day communication happens.
- **Caricature is the failure mode.** Stacking "like" and clarifying questions is parody. One clarifying frame plus one clean structure is voice.
- **Human pass before publish.**

---

## How this was built

- **Source:** Gong call transcripts (spoken voice), attributed to Adi by his first-person self-introduction within each call ("my name is Adi, I lead the EMEA sales team," "my name is Adi, I'm with the revenue team"), since Gong speaker IDs reset per call. Background draws on his LinkedIn profile.
- **Corpus:** ~2,700 words across 4 confirmed customer-facing calls.
- **Excluded:** A separate EMEA business-development person whose bio (a prior role at a bug-bounty firm, based in Lisbon) does not match Adi's was caught by an early role-based match and removed, so a different individual's voice did not contaminate his. This is also why the matcher was tightened to his name specifically.

---

## Exemplars (few-shot, lightly cleaned)

Real lines, filler trimmed and artifacts fixed, flavor intact.

- "I have a question, because I'm not yet clear on exactly what you want to achieve."
- "I think we should cover two products that get you there. The first is our sequencer-level integration, for both security and compliance."
- "We work with chains in two ways. We either monitor the chain from the outside and trigger an onchain action, or we integrate at the sequencer and protect directly."
- "In most cases we detect in advance, and then we prevent the attack using automated workflows."
- "If you find this valuable for your operation, I will walk you through the system so you can see all the capabilities."
- "I joined Hypernative three years ago. I know the products inside out, and the customers."
