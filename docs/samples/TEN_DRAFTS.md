# Milestone: ten drafts for human review

Generated offline from the synthetic sample exports in `backend/tests/fixtures/` with the deterministic local writer. Research sources are **labelled sample data** (not current news), so every draft is routed to human review.

## Profile summary

Evidence suggests hands-on work with Python, PostgreSQL, React, FastAPI, TypeScript, LLM Applications; currently exploring Kubernetes, Docker. Review and approve each claim below.

| Claim | Type | Status | Confidence | Evidence |
|---|---|---|---|---|
| Python | demonstrated_skill | evidence_backed | 0.95 | 4 |
| PostgreSQL | demonstrated_skill | evidence_backed | 0.84 | 3 |
| React | demonstrated_skill | evidence_backed | 0.74 | 2 |
| FastAPI | demonstrated_skill | evidence_backed | 0.71 | 2 |
| TypeScript | demonstrated_skill | evidence_backed | 0.71 | 2 |
| LLM Applications | demonstrated_skill | evidence_backed | 0.71 | 2 |
| FastAPI | stated_experience | evidence_backed | 0.65 | 2 |
| PostgreSQL | stated_experience | evidence_backed | 0.65 | 2 |
| LLM Applications | stated_experience | evidence_backed | 0.65 | 2 |
| Writing style | communication_style | evidence_backed | 0.6 | 3 |
| Python | stated_experience | evidence_backed | 0.55 | 1 |
| React | stated_experience | evidence_backed | 0.55 | 1 |
| TypeScript | stated_experience | evidence_backed | 0.55 | 1 |
| Testing / QA | stated_experience | evidence_backed | 0.55 | 1 |
| Recurring viewpoints | opinion_pattern | hypothesis | 0.4 | 2 |
| Kubernetes | emerging_interest | evidence_backed | 0.35 | 1 |
| Docker | emerging_interest | evidence_backed | 0.35 | 1 |
| SQL | unsupported_assumption | hypothesis | 0.15 | 1 |
| Next.js | unsupported_assumption | hypothesis | 0.15 | 1 |
| GraphQL | unsupported_assumption | hypothesis | 0.15 | 1 |

## Drafts

### 1. Linkedin — personal_lesson

*Risk:* **medium** · *Flags:* personal_experience, uncertain_research · *Checks needing attention:* personal_claim_integrity · *Status:* needs_review

```text
Notes from my hands-on React work.

React Server Components data-fetching patterns in practice [1].

The core point from Example Docs (sample data) [1]: "How teams structure data fetching with React Server Components and the App Router, including caching trade-offs and common pitfalls when migrating client components."

I work hands-on with React, so this one is close to my day-to-day.

What I'd take from it:

→ If you try this, start with one small, isolated change you can measure.

→ Check the defaults and configuration first — that's where surprises usually hide.

→ Write the decision down so the next iteration starts from evidence, not memory.

How are you handling this in your React work?

[1] https://docs.example.org/react/0

#React #FrontendEngineering
```

### 2. X — personal_lesson

*Risk:* **medium** · *Flags:* personal_experience, uncertain_research · *Checks needing attention:* personal_claim_integrity · *Status:* needs_review

```text
Notes from my hands-on TypeScript work.

TypeScript strict mode adoption: lessons from incremental migration [1].
The core point from Example Docs (sample data) [1]: "Patterns for enabling strict mode in large TypeScript codebases incrementally, with tooling tips and the bugs it surfaced."
I work hands-on with TypeScript, so this one is close to my day-to-day.
If you try this, start with one small, isolated change you can measure.
Check the defaults and configuration first — that's where surprises usually hide.
Write the decision down so the next iteration starts from evidence, not memory.
How are you handling this in your TypeScript work?
[1] https://docs.example.org/typescript/0
```

### 3. Facebook — personal_lesson

*Risk:* **medium** · *Flags:* personal_experience, uncertain_research · *Checks needing attention:* personal_claim_integrity · *Status:* needs_review

```text
Notes from my hands-on LLM Applications work.

Evaluating RAG pipelines: retrieval quality before prompt tweaks [1].

The core point from Example Docs (sample data) [1]: "Why retrieval metrics should be measured before prompt engineering in retrieval-augmented generation systems, with an evaluation checklist."

I work hands-on with LLM Applications, so this one is close to my day-to-day.

A few practical takeaways:

• If you try this, start with one small, isolated change you can measure.

• Check the defaults and configuration first — that's where surprises usually hide.

• Write the decision down so the next iteration starts from evidence, not memory.

How are you handling this in your LLM Applications work?

[1] https://docs.example.org/llm/0

#LlmApplications #Ai
```

### 4. Linkedin — analysis

*Risk:* **medium** · *Flags:* uncertain_research · *Checks needing attention:* none · *Status:* needs_review

```text
Two ways to approach PostgreSQL — and the choice is less obvious than it looks.

pgvector performance tuning for semantic search workloads [1].

The core point from Example Docs (sample data) [1]: "Index choices (HNSW vs IVFFlat), recall/latency trade-offs and memory planning for vector search inside PostgreSQL."

What I'd take from it:

→ Pick based on your constraints (team skills, scale, operational cost), not popularity.

→ Prototype both against one realistic workload before committing.

→ Keep an exit path: isolate the choice behind a small interface.

How are you handling this in your PostgreSQL work?

[1] https://docs.example.org/postgres/0

#Postgresql #DataEngineering
```

### 5. X — personal_lesson

*Risk:* **medium** · *Flags:* personal_experience, uncertain_research · *Checks needing attention:* personal_claim_integrity · *Status:* needs_review

```text
Notes from my hands-on LLM Applications work.

Prompt injection risks in AI agents that browse the web [1].
The core point from Example Docs (sample data) [1]: "How untrusted web content can manipulate tool-using AI agents and the isolation patterns that reduce risk."
I work hands-on with LLM Applications, so this one is close to my day-to-day.
If you try this, start with one small, isolated change you can measure.
Check the defaults and configuration first — that's where surprises usually hide.
Write the decision down so the next iteration starts from evidence, not memory.
How are you handling this in your LLM Applications work?
[1] https://docs.example.org/agents/0
```

### 6. Facebook — analysis

*Risk:* **medium** · *Flags:* uncertain_research · *Checks needing attention:* none · *Status:* needs_review

```text
Two ways to approach Python — and the choice is less obvious than it looks.

Python packaging in 2026: a practical guide to pyproject-based workflows [1].

The core point from Example Docs (sample data) [1]: "Comparing modern Python packaging tools and lockfile workflows for application teams."

A few practical takeaways:

• Pick based on your constraints (team skills, scale, operational cost), not popularity.

• Prototype both against one realistic workload before committing.

• Keep an exit path: isolate the choice behind a small interface.

How are you handling this in your Python work?

[1] https://docs.example.org/python/0

#Python #Backend
```

### 7. Linkedin — analysis

*Risk:* **medium** · *Flags:* uncertain_research · *Checks needing attention:* none · *Status:* needs_review

```text
Most React problems like this don't start where you'd expect.

Accessibility debt in React apps: an audit checklist [1].

The core point from Example Docs (sample data) [1]: "Keyboard navigation, focus management and ARIA misuse found in typical React application audits."

What I'd take from it:

→ Look for the root cause in configuration and defaults, not just code.

→ Add monitoring for the early warning signs so you catch it before users do.

→ Document the mitigation and share it with the team.

How are you handling this in your React work?

[1] https://docs.example.org/a11y/0

#React #FrontendEngineering
```

### 8. X — explainer

*Risk:* **medium** · *Flags:* uncertain_research · *Checks needing attention:* none · *Status:* needs_review

```text
Python folks: this one matters more than the headline suggests.

Designing idempotent REST APIs with FastAPI and PostgreSQL [1].
The core point from Example Docs (sample data) [1]: "Idempotency keys, unique constraints and retry-safe handlers for payment-like operations in Python APIs."
Revisit where your current Python setup makes assumptions this could change.
Measure before and after — a quick benchmark beats a long debate.
Write down the decision and the reason, so the next person doesn't have to rediscover it.
How are you handling this in your Python work?
[1] https://docs.example.org/fastapi/0
```

### 9. Facebook — personal_lesson

*Risk:* **medium** · *Flags:* personal_experience, uncertain_research · *Checks needing attention:* personal_claim_integrity · *Status:* needs_review

```text
Notes from my hands-on Python work.

Slimmer Docker images for Python services: multi-stage build patterns [1].

The core point from Example Docs (sample data) [1]: "Reducing image size and attack surface for Python services with multi-stage builds and distroless bases."

I work hands-on with Python, so this one is close to my day-to-day.

A few practical takeaways:

• If you try this, start with one small, isolated change you can measure.

• Check the defaults and configuration first — that's where surprises usually hide.

• Write the decision down so the next iteration starts from evidence, not memory.

How are you handling this in your Python work?

[1] https://docs.example.org/docker/0

#Python #Backend
```

### 10. Linkedin — tutorial

*Risk:* **medium** · *Flags:* uncertain_research · *Checks needing attention:* none · *Status:* needs_review

```text
A small Testing / QA pattern worth trying this week.

Getting started with web application penetration testing labs [1].

The core point from Example Docs (sample data) [1]: "Setting up legal practice labs, Burp Suite basics, and a learning path for aspiring penetration testers."

What I'd take from it:

→ Start with the smallest version you can test in isolation.

→ Add a test that fails without the change, so you know it's doing something.

→ Roll it out behind a flag before making it the default.

How are you handling this in your Testing / QA work?

[1] https://docs.example.org/pentest/0

#TestingQa #QualityEngineering
```
