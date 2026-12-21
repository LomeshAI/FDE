# HLSA Writing Guide

## Contents
1. Reading the requirements doc
2. Choosing the architectural style
3. Default reference stacks
4. Quality-attribute tactics
5. Security and compliance patterns
6. LLM and agent systems
7. Writing ADRs
8. ID scheme
9. Final quality checklist

---

## 1. Reading the requirements doc

Extract these before designing anything, because every later section is traced back to them:

| From the requirements doc | Use it for |
|---------------------------|------------|
| Executive summary, scope, phasing | Sections 1–2; what the MVP architecture must cover versus what only needs a seam for later |
| Personas, user journeys | Actors on the context diagram; runtime flows in Section 6 |
| FRs grouped by area (FR-AREA-nn) | Candidate components; one area usually maps to one module or service |
| NFRs | Quality scenarios (3.2), tactics (12), sizing (10.3) |
| Data entities and retention | Data stores (7.1), classification, backup |
| Integrations (INT-nn) | Integration table (8), external boxes on diagrams |
| Business rules (BR-nn) | Where each rule is enforced (which component, which layer) |
| Constraints | Mandated tech: record as "Accepted (mandated)" ADRs, never re-litigate |
| Assumptions (A-n) | 3.4: which design choices fall over if an assumption is wrong |
| Open questions (Q-n) | Design so the answer is a configuration change where possible; otherwise raise a DQ |

If the input lacks numbered IDs (an informal spec), assign your own (R-01 …) in a table in 3.1 so traceability still works, and say so in 1.3.

## 2. Choosing the architectural style

Pick the simplest style that meets the drivers; justify any extra complexity with a requirement ID.

| Signals in the requirements | Style that usually fits |
|-----------------------------|-------------------------|
| Small team, one product, < ~20 FR areas, launch in months | Modular monolith with clear module boundaries |
| Timeboxed prototype, CLI or batch, single user | Single process, file or SQLite storage, no server |
| Independent scaling or release cadence per area, several teams | A few services split by business capability |
| Bursty or long-running work, third-party latency, retries | Async jobs and a queue behind an API |
| Many consumers of the same enterprise systems | Shared integration layer (API gateway, MCP servers) |
| Spiky low traffic, ops-light | Serverless functions with managed services |

Avoid microservices by default: they add network failure modes, distributed data and ops cost that small teams pay for without a requirement asking for them.

## 3. Default reference stacks

Use these when the requirements are silent. Mark each as **Proposed** in Section 9 with one alternative, and create an ADR for the cloud and primary datastore choices. If the requirements or the organisation mandate a stack (Azure shop, on-prem, GCP), use it instead.

| Layer | Default (AWS) | Typical alternative |
|-------|---------------|---------------------|
| Web front end | React + TypeScript, served from S3 + CloudFront | Next.js on Vercel/Amplify |
| Mobile | React Native or Flutter (one codebase, two stores) | Native Swift/Kotlin when device features dominate |
| API / backend | Containerised service (Node.js/TypeScript or Python/FastAPI, Java/Spring for Java shops) on ECS Fargate | Lambda for spiky low traffic; EKS for many services |
| Relational data | Amazon RDS / Aurora PostgreSQL, Multi-AZ | Azure SQL / Cloud SQL |
| Cache / sessions | ElastiCache Redis | DynamoDB with TTL |
| Files / documents | S3 with SSE-KMS, versioning, lifecycle rules | Azure Blob |
| Async / queue | SQS (+ DLQ); EventBridge for events | Kafka/MSK when streams and replay are needed |
| Scheduler | EventBridge Scheduler | Cron in a worker |
| Identity (workforce) | Organisation IdP via OIDC/SAML (Entra ID, Okta) | Cognito for small orgs |
| Identity (customers) | Cognito or Auth0 | Firebase Auth |
| Secrets | AWS Secrets Manager + KMS | HashiCorp Vault |
| Push / email / SMS | SNS/FCM/APNs, SES, Twilio | OneSignal, SendGrid |
| Edge security | AWS WAF, API Gateway or ALB | Cloudflare |
| Observability | CloudWatch + OpenTelemetry; Sentry for clients | Datadog, Grafana stack |
| IaC / CI/CD | Terraform; GitHub Actions | CDK; GitLab CI |
| LLM | Claude via Anthropic API; via Amazon Bedrock when data must stay in the AWS account or a BAA/residency path requires it | Claude on Google Vertex AI |

Always use current model names from the environment (for example `claude-opus-5-5`, `claude-sonnet-5-5`, `claude-haiku-5-5`), and match model to task: a larger model for reasoning-heavy steps, a smaller one for high-volume classification.

## 4. Quality-attribute tactics

Turn each NFR into a tactic on a named component; a tactic with no component is not a design.

| Quality | Tactics |
|---------|---------|
| Performance | Caching (CDN, Redis, prompt caching for LLMs), pagination, async offload, read replicas, connection pooling, payload trimming |
| Scalability | Stateless services + autoscaling (state target, min/max tasks), queue-based load levelling, partitioning |
| Availability | Multi-AZ, health checks, retries with exponential backoff + jitter, circuit breakers, graceful degradation (partial results with notice), DLQs |
| Recoverability | Point-in-time recovery, cross-region backup copies, RPO/RTO per store, restore drills |
| Consistency | Single source of truth per entity, idempotency keys on writes, optimistic locking, outbox pattern for events |
| Security | Least privilege IAM, per-user delegated tokens, encryption in transit/at rest, WAF, input validation, audit logs |
| Maintainability | Module boundaries, contract tests, versioned APIs, config without redeploy, IaC |
| Observability | Structured logs with correlation IDs, RED metrics, traces, SLO-based alerts, business KPI dashboards |
| Cost | Right-sizing, autoscale to zero where possible, batch APIs, model tiering, budgets and alerts |
| Accessibility / usability | Design system with WCAG 2.1 AA components, automated a11y checks in CI |

## 5. Security and compliance patterns

| Domain signal | Architecture must show |
|---------------|------------------------|
| Health data (HIPAA) | BAA with every vendor touching PHI (cloud, LLM provider, email/SMS); PHI-eligible services only; audit log of access; minimum necessary; encryption; 6-year audit retention |
| Payments (PCI DSS) | Card data never touches your servers: hosted fields / checkout (Stripe, Adyen); webhook signature verification; SAQ A scope |
| EU personal data (GDPR) | Data residency region, DPA with processors, data-subject rights flows (export, erase), retention jobs |
| Finance records (SOX) | Immutable audit trail, segregation of duties, approval workflows |
| Children (COPPA) | Parental consent flow, minimal data |

Draw trust boundaries (groups) on the container and deployment diagrams: internet, DMZ/edge, application, data, third parties. Every arrow crossing a boundary needs an authentication mechanism in Section 8 or 11.

## 6. LLM and agent systems

When the requirements include an LLM, agent, tools or MCP, the architecture must make these explicit:

- **Where the model runs and who executes tools.** Client-side tools are executed by your code; server-side tools (web search, code execution) by the provider. Anything touching client systems or regulated data is a client-side tool or an MCP server.
- **Tool layer.** Few, well-described tools; read tools separate from write tools; typed input schemas with enums; trimmed outputs.
- **MCP.** One MCP server per enterprise system family, reused by any host; Streamable HTTP + OAuth 2.1 for remote servers; resources for app-controlled read-only data, tools for model-chosen actions, prompts for user-invoked templates.
- **Secure call path.** Model proposes → policy check (allowlist, scope, limits) → human approval for writes or money → executor with per-user token from vault → target system → sanitise output, mark untrusted → audit log at each step.
- **Reliability.** Timeouts, retries with backoff, `is_error` results with guidance, call caps per task, idempotency keys on writes.
- **Prompt injection.** Tool output is untrusted data; write actions still require policy + approval regardless of what the model read.
- **Cost and evaluation.** Token logging per request, prompt caching, batch API for offline volume, an evaluation harness and golden set in CI.
- **Skills.** Packaged procedures (SKILL.md) loaded on demand, versioned and reviewed like code.

## 7. Writing ADRs

One ADR per decision that is costly to reverse or that a reviewer would ask "why?" about: style, cloud, primary datastore, identity approach, integration pattern, LLM hosting, sync vs async. Typically 5–10 ADRs.

- **Status:** "Accepted (mandated)" when the requirements fix it; otherwise "Proposed".
- **Context:** cite the requirement IDs that force the decision.
- **Alternatives:** at least one real alternative with the reason it lost.
- **Consequences:** include the negative ones; a decision with no downside was not a decision.

## 8. ID scheme

Requirement IDs are reused verbatim from the input. New IDs introduced by the HLSA:

| Prefix | Meaning |
|--------|---------|
| C-nn | Component / building block |
| QS-nn | Quality attribute scenario |
| ADR-nn | Architecture decision |
| TR-n | Technical risk |
| DQ-n | Open design question |
| D-nn | Diagram page in the single `.drawio` file (Appendix A) |

## 9. Final quality checklist

- [ ] Every template section is present; "Not applicable: reason" rather than deleting.
- [ ] Every Must FR and every NFR appears in the traceability table (16) with at least one component.
- [ ] Every component in 5.2 appears on the container diagram, and every box on the diagram is in 5.2.
- [ ] Every INT from the requirements appears in Section 8 and on the context diagram.
- [ ] Every mandated technology is used and recorded as an "Accepted (mandated)" ADR; every proposed choice has a rationale and an alternative.
- [ ] Every NFR target has a tactic, a component and a verification method in Section 12.
- [ ] At least one runtime flow shows a failure path.
- [ ] Domain compliance obligations are mapped in 11.5.
- [ ] Open requirement questions (Q-n) that affect the design are reflected in DQ-n or in 3.4.
- [ ] Diagrams were generated by the script without errors into one multi-page `.drawio` file and a matching `.mermaid.md` file, and every page is listed in Appendix A.
- [ ] Every diagram reference in the document is followed by that page's Mermaid block, copied unchanged.
- [ ] No code, class diagrams, detailed DB schemas or estimates.
