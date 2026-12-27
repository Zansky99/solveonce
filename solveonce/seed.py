"""Realistic global seed: a B2B SaaS knowledge base + support tickets.
The fictional product is 'NimbusDesk' (global helpdesk SaaS). KB docs are
deliberately broad — stuffing all of them into every prompt is the expensive
baseline SolveOnce replaces with a Meko context slice."""

KB_DOCS = [
 ("SSO & SAML setup guide",
  "NimbusDesk supports SAML 2.0 SSO with Okta, Microsoft Entra ID, Google Workspace and OneLogin. "
  "Configure under Settings > Security > SSO: paste the IdP metadata URL, set the entity ID to "
  "https://app.nimbusdesk.example/saml/metadata, and map attributes email, firstName and lastName. "
  "NameID format must be emailAddress. After saving, use Test connection before enforcing SSO for the "
  "whole workspace. Enforcing SSO disables password login for members but workspace owners keep a "
  "break-glass password login. SCIM provisioning is available on the Scale plan and syncs groups every "
  "15 minutes. Common errors: invalid audience URI means the entity ID in the IdP does not match; "
  "signature validation failed usually means the signing certificate in NimbusDesk is stale after an "
  "IdP certificate rotation — re-import metadata. JIT provisioning creates accounts on first login when "
  "enabled; otherwise users must be invited first. Session lifetime follows the IdP policy, capped at "
  "30 days. For Entra ID, set the reply URL to https://app.nimbusdesk.example/saml/acs and identifier "
  "to the same entity ID. RelayState is preserved for deep links into tickets."),
 ("Billing, invoices and payment methods",
  "Workspace owners manage billing under Settings > Billing. Plans are Starter, Growth and Scale, "
  "billed per agent seat monthly or annually with a 20 percent annual discount. Invoices are issued on "
  "the 1st of the month in USD, EUR or GBP depending on the billing country, and include VAT where "
  "applicable; EU customers can add a VAT ID to reverse-charge. Payment methods: Visa, Mastercard, "
  "Amex, SEPA direct debit and ACH. Failed payments retry on days 1, 3 and 7, then the workspace enters "
  "read-only grace mode for 14 days before suspension. Seat changes prorate immediately; removing seats "
  "creates account credit applied to the next invoice. Refunds for annual plans are pro-rated within "
  "the first 30 days. To change the billing email, an owner updates Settings > Billing > Invoice "
  "recipients; invoices are also downloadable as PDF and CSV from the invoice history table. Purchase "
  "orders are supported on annual Scale contracts with net-30 terms."),
 ("API authentication and rate limits",
  "The NimbusDesk REST API uses bearer API keys created under Settings > Developers. Keys are scoped: "
  "read-only, read-write or admin, and can be restricted by IP allowlist. Rate limits are 600 requests "
  "per minute per workspace on Growth and 3000 per minute on Scale; burst allowance is 2x for 10 "
  "seconds. Exceeding the limit returns HTTP 429 with a Retry-After header and X-RateLimit-Remaining. "
  "Use cursor pagination with limit up to 100 and the next_cursor field; offset pagination was removed "
  "in API v2. Idempotency keys are supported on POST endpoints via the Idempotency-Key header and are "
  "stored for 24 hours. All timestamps are ISO 8601 UTC. API versioning is by date header "
  "Nimbus-Version; breaking changes ship under a new date version with 12 months of support. Sandbox "
  "workspaces mirror production data shapes with synthetic customers."),
 ("Webhooks: delivery, retries and signatures",
  "Webhooks fire on ticket.created, ticket.updated, ticket.resolved, customer.replied and sla.breached. "
  "Each delivery is a POST with JSON body and headers X-Nimbus-Event, X-Nimbus-Delivery and "
  "X-Nimbus-Signature, an HMAC-SHA256 of the raw body using your endpoint secret. Verify the signature "
  "before parsing. Deliveries time out after 10 seconds; non-2xx responses retry with exponential "
  "backoff at 1m, 5m, 30m, 2h and 12h, then the endpoint is marked failing and an email is sent to "
  "workspace owners. Replay any delivery from Settings > Developers > Webhook log within 30 days. "
  "Endpoints must be HTTPS with a valid certificate; self-signed certificates are rejected. Order of "
  "events is not guaranteed — use the event timestamp and ticket version field to reconcile. Payloads "
  "include the full ticket object, changed fields and the actor."),
 ("Email channel: forwarding, SPF and DKIM",
  "Connect a support mailbox by forwarding to your workspace address or via Gmail/Outlook OAuth. For "
  "custom domains, add the SPF include and two DKIM CNAME records shown under Settings > Channels > "
  "Email, then verify; DNS propagation can take up to 24 hours. Outbound mail failing SPF alignment "
  "usually means a second SPF record exists — merge includes into one record. DMARC policy of the "
  "sending domain applies. Threading uses Message-ID references; customers replying from a different "
  "address create a new ticket unless merged manually. Attachments up to 25 MB are accepted; larger "
  "files are replaced with a download link. Auto-replies and out-of-office messages are detected and "
  "do not reopen resolved tickets."),
 ("SLA policies and business hours",
  "SLA policies define first-response and resolution targets per priority: urgent 1h/8h, high 4h/24h, "
  "normal 8h/72h, low 24h/5d by default. Targets count business hours when a business-hours calendar "
  "is attached; calendars support per-weekday hours, holidays per country and multiple timezones for "
  "follow-the-sun teams. Breach warnings fire at 75 percent of target. Pausing an SLA happens "
  "automatically while a ticket is in Pending or On-hold status. SLA reporting shows attainment per "
  "policy, team and agent, exportable to CSV. Changing a policy applies to new tickets only; existing "
  "tickets keep the policy snapshot from creation."),
 ("Automations, macros and triggers",
  "Triggers run on ticket events with conditions on status, priority, tags, channel and custom fields; "
  "actions include assign, tag, set priority, send webhook and notify Slack. Automations run hourly on "
  "time-based conditions such as hours since last reply. Macros are agent-applied bundles of actions "
  "plus a canned response, shareable per team. Rules execute in order; a trigger can stop processing "
  "later rules with the stop action. Test mode shows which rules would fire on a sample ticket without "
  "applying changes. Circular trigger protection caps rule executions at 20 per ticket update."),
 ("Data export, GDPR and retention",
  "Workspace owners can export all tickets, customers and attachments as JSON + CSV under Settings > "
  "Data > Export; exports complete within a few hours for large workspaces and download links expire "
  "after 7 days. GDPR tools include customer data erasure (anonymises PII while keeping ticket "
  "statistics), data processing addendum download, and EU data residency on Scale (Frankfurt region). "
  "Retention policies auto-delete resolved tickets after a configurable period from 90 days to 7 years. "
  "Audit log retains admin actions for 1 year on Growth and 7 years on Scale. Sub-processors are "
  "listed at the trust centre with 30-day change notice."),
 ("Mobile apps and notifications",
  "iOS and Android apps support push notifications for assignments, mentions and SLA warnings. "
  "Notification preferences are per device; quiet hours follow the agent timezone. Offline mode queues "
  "replies and syncs on reconnect. Biometric unlock can be enforced by workspace policy. Push delivery "
  "problems on Android usually trace to battery optimisation killing the app; whitelist NimbusDesk. "
  "The apps require iOS 16+ / Android 11+."),
 ("Integrations: Slack, Salesforce, Jira",
  "Slack integration posts new tickets to a channel and lets agents reply in thread; connect via "
  "Settings > Integrations > Slack with workspace admin approval. Salesforce syncs accounts and "
  "contacts two-way every 15 minutes; field mapping is configurable. Jira integration links tickets to "
  "issues, syncs status and comments, and supports Jira Cloud and Data Center 9+. All integrations use "
  "OAuth and can be disconnected by owners, which revokes tokens immediately."),
 ("Custom fields, forms and ticket types",
  "Custom fields (text, dropdown, checkbox, date, regex-validated) can be required per ticket form. "
  "Multiple forms per brand let different products collect different data. Field visibility can be "
  "agent-only or customer-visible. Changing a dropdown option value does not rewrite historical "
  "tickets. API access uses the field key, stable across label renames."),
 ("Multi-brand and help centre theming",
  "Scale workspaces can run multiple brands, each with its own help centre domain, email addresses, "
  "forms and theme. Custom domains need a CNAME to help.nimbusdesk.example plus automatic TLS. Theme "
  "editor supports colours, logo, fonts and custom CSS on Scale. Articles support 40 locales with "
  "fallback to the default language; machine translation suggestions are available but require human "
  "approval before publishing."),
 ("Security: 2FA, sessions and audit",
  "Two-factor authentication via TOTP or WebAuthn can be enforced workspace-wide. Admins can revoke "
  "sessions per user or globally under Settings > Security > Sessions. IP allowlisting restricts agent "
  "logins to office/VPN ranges. Password policy minimum is 12 characters with breach-list screening. "
  "NimbusDesk is SOC 2 Type II and ISO 27001 certified; penetration test summaries are available under "
  "NDA from the trust centre."),
 ("Importing from Zendesk, Intercom and CSV",
  "Importers migrate tickets, customers, organisations, articles and macros. Zendesk import uses API "
  "token auth and preserves ticket IDs as external references, timestamps and tags; attachments over "
  "25 MB are linked instead of copied. Intercom import maps conversations to tickets and contacts to "
  "customers. CSV import supports up to 100k rows per file with column mapping and duplicate detection "
  "by email. Imports run in the background; a dry-run report shows errors before committing."),
 ("Reporting and CSAT",
  "Dashboards cover volume, first response, resolution time, backlog and CSAT. CSAT surveys send 1 hour "
  "after resolution by default, with a 1-5 scale and optional comment; reminders after 3 days. Reports "
  "can be scheduled by email weekly or monthly, and every chart exports to CSV. Custom metrics use a "
  "formula builder over ticket fields. Data refreshes every 15 minutes; historical backfill covers "
  "24 months."),
 ("Voice channel and call recording",
  "Voice numbers are available in 60+ countries; porting existing numbers takes 2-4 weeks with a "
  "letter of authorisation. Call recording can be enabled per number with a consent announcement; "
  "recordings are stored encrypted and transcribed automatically in 30 languages. IVR menus route by "
  "keypad to teams. Voicemail transcribes into a ticket. Emergency calling is not supported."),
]

SEED_TICKETS = [
 {
  "id": "TCK-1042", "customer": "Lena Fischer", "company": "Nordwind Logistics (Berlin, DE)",
  "channel": "email", "language": "en",
  "subject": "Okta SAML login broken since this morning — assertion expired",
  "body": ("Since about 09:00 Berlin time our agents cannot log in via Okta SSO. The error page says "
           "'SAML assertion expired or not yet valid'. Nothing changed in our Okta config. Password "
           "login still works for owners. About 40 agents are locked out and our morning shift is "
           "answering customers from personal inboxes. Please help urgently."),
 },
 {
  "id": "TCK-1043", "customer": "Mateo Alvarez", "company": "Andes Retail Group (Santiago, CL)",
  "channel": "chat", "language": "en",
  "subject": "SSO login fails: assertion not yet valid (Okta)",
  "body": ("Our team in Santiago gets 'SAML assertion expired or not yet valid' when signing in with "
           "Okta SSO since today. Owners can still use password login. We did not change anything in "
           "Okta. Around 25 agents affected. Is this a known issue?"),
 },
 {
  "id": "TCK-1044", "customer": "Priya Nair", "company": "Kaveri Fintech (Bengaluru, IN)",
  "channel": "email", "language": "en",
  "subject": "Webhook deliveries stopped after we rotated our endpoint secret",
  "body": ("We rotated the webhook signing secret yesterday and since then our endpoint returns 401 "
           "for every delivery, so ticket events no longer reach our CRM. We verify X-Nimbus-Signature "
           "as HMAC-SHA256 of the JSON body. What are we missing?"),
 },
 {
  "id": "TCK-1045", "customer": "Tom Becker", "company": "Becker & Sohn GmbH (Munich, DE)",
  "channel": "email", "language": "en",
  "subject": "Invoice shows VAT even though we added our VAT ID",
  "body": ("Our March invoice includes 19% VAT although I added our German VAT ID in billing settings "
           "last month. We expected reverse charge. Can you reissue the invoice without VAT?"),
 },
 {
  "id": "TCK-1046", "customer": "Aiko Tanaka", "company": "Sakura Commerce (Tokyo, JP)",
  "channel": "chat", "language": "en",
  "subject": "API returns 429 during our nightly sync",
  "body": ("Our nightly sync pushes about 2,000 ticket updates in 10 minutes and starts receiving "
           "HTTP 429 halfway. We are on the Growth plan. How should we pace requests and retry?"),
 },
]

KB_DOCS += [
 ("Password reset and account recovery", "Agents reset passwords from the login page; links expire after 1 hour and invalidate existing sessions on other devices. Owners can force-reset any member under Settings > Team. Locked accounts after 10 failed attempts unlock after 30 minutes or by owner action. Recovery codes for 2FA are shown once at enrolment; owners can reset a member's 2FA after identity verification."),
 ("Teams, roles and permissions", "Roles are owner, admin, agent and light agent. Light agents can view and comment internally but not reply to customers, and are free. Custom roles on Scale grant granular permissions such as billing access, macro editing or report export. Team assignment rules route tickets by skill, language or region with round-robin or load-balanced strategies."),
 ("Customer portal and ticket deflection", "The customer portal shows ticket history, status and help-centre search. Deflection widgets suggest articles while customers type their question; accepted suggestions are tracked as deflected tickets. Portal SSO reuses the workspace IdP. Guest ticket submission can be disabled to require sign-in."),
 ("Macros and canned responses library", "Shared macros live under Settings > Macros with categories per team. Macros support placeholders for customer name, ticket ID and agent name. Usage analytics show most-applied macros and CSAT after macro replies. Personal macros are visible only to their creator."),
 ("Business hours and holiday calendars", "Calendars define working hours per weekday and holiday lists per country (DE, US, JP, BR and 40 more). Multiple calendars support follow-the-sun coverage across Berlin, Bengaluru and Santiago. SLA clocks pause outside business hours when the policy is calendar-bound."),
 ("Ticket merging, splitting and linking", "Merge duplicate tickets from the ticket menu; the merged ticket keeps the earliest SLA clock and all requesters become followers. Split a ticket to separate a second issue into its own thread with copied history. Link related tickets to see them side by side during incident handling."),
 ("Spam, blocklists and abuse controls", "Inbound spam scoring quarantines suspicious mail for review. Block sender addresses or domains under Settings > Channels > Email > Blocklist. Rate limits per requester prevent ticket flooding; CAPTCHA protects public forms. Suspended customers' tickets auto-close."),
 ("Attachments and file security", "Attachments up to 25 MB per file, scanned for malware before download. Executable types are blocked by default; owners can allow-list extensions. Files are stored encrypted at rest with per-workspace keys on Scale. Download links expire after 7 days and require agent authentication."),
 ("Search and saved views", "Full-text search covers tickets, customers and articles with filters for status, assignee, tags and dates. Saved views pin filtered queues to the sidebar per team. Search syntax supports quotes, negation and field prefixes such as tag:vip. Indexing lag is under one minute."),
 ("Custom objects and relationships", "Scale workspaces define custom objects (assets, subscriptions, devices) with fields and relationships to customers and tickets. Agents see linked objects in the ticket sidebar. API CRUD is available for every object type with the same rate limits as tickets."),
 ("AI answer bot and suggested replies", "The answer bot drafts replies grounded in your help centre and resolved tickets, with citations agents can inspect. Suggestions never send automatically unless auto-resolve confidence exceeds the owner-set threshold. Bot performance reports show acceptance rate and CSAT of bot-assisted replies."),
 ("Quality assurance and scorecards", "QA reviewers score sampled tickets against scorecards (accuracy, tone, process). Calibration sessions align reviewers. Scores trend per agent and team; low scores can trigger coaching workflows. Scorecards are customisable per channel."),
 ("Workforce management and forecasting", "Forecast ticket volume by hour from 12 months of history, plan shifts per team and track adherence. Intraday alerts fire when backlog or wait time breaches thresholds. Schedule exports sync to Google Calendar and Outlook."),
 ("Outbound campaigns and proactive messages", "Send proactive in-app or email messages to customer segments based on plan, usage or open tickets. Campaigns respect opt-outs and frequency caps. A/B test subject lines; delivery and reply rates report per campaign."),
 ("Status page and incident communication", "Publish a public status page with component health, incident updates and subscriber notifications by email, SMS or webhook. Incidents link to affected tickets so agents see one source of truth. Postmortems publish to the same page."),
 ("Audit log and compliance exports", "Every admin action, permission change, export and login is audit-logged with actor, IP and timestamp. Export logs to your SIEM via webhook or scheduled S3 delivery. Retention is 1 year on Growth, 7 years on Scale. SOC 2 and ISO 27001 reports are in the trust centre."),
 ("Sandbox and staging workspaces", "Scale includes a sandbox workspace mirroring configuration without customer data. Test triggers, macros, SSO and integrations safely, then promote configuration to production with one click. Sandbox data resets weekly."),
 ("Phone numbers, IVR and voicemail", "Provision local numbers in 60+ countries or port existing ones. IVR menus route callers by language and topic; business-hours rules send after-hours calls to voicemail, transcribed into tickets. Call recordings require consent announcements where law demands."),
 ("Social channels: X, Facebook, WhatsApp", "Connect X mentions and DMs, Facebook pages and WhatsApp Business numbers as ticket channels. Replies respect platform windows (WhatsApp 24-hour rule with template messages outside it). Sentiment tagging flags angry posts for priority handling."),
 ("E-commerce integrations: Shopify, Stripe", "Shopify sidebar shows orders, refunds and fulfilment status beside the ticket; agents can refund without leaving NimbusDesk. Stripe integration shows subscriptions and payment failures, and can retry cards or send payment links. Both connect via OAuth in minutes."),
 ("Developer platform: apps and marketplace", "Build private apps with the Apps SDK (React sidebar widgets, serverless functions, scheduled jobs). Public marketplace apps pass security review. API keys, OAuth apps and webhook secrets are managed per workspace with rotation reminders."),
 ("Data residency and regions", "Choose US (Virginia), EU (Frankfurt) or APAC (Singapore) residency at workspace creation; data, backups and search indexes stay in-region. Migration between regions is a paid professional service with under 4 hours downtime."),
 ("Backup, uptime and disaster recovery", "NimbusDesk targets 99.99 percent uptime on Scale with multi-AZ deployment. Backups run hourly with 35-day retention; point-in-time restore is available to support on request. RPO is 1 hour, RTO 4 hours. Status history is public."),
 ("Onboarding and migration services", "Free guided onboarding includes channel setup, SLA design and agent training webinars. Paid migration moves historical tickets, articles and macros from Zendesk, Intercom, Freshdesk or CSV with validation reports before cutover."),
 ("Pricing plans compared", "Starter covers email tickets and help centre for small teams. Growth adds automations, SLA, CSAT and integrations. Scale adds SSO/SCIM, custom roles, sandbox, data residency and 99.99 percent uptime SLA. All plans include unlimited light agents and customers."),
 ("Accessibility and localisation", "Agent workspace meets WCAG 2.2 AA; help centres support 40 locales with RTL layouts for Arabic and Hebrew. Date, number and currency formats follow each user's locale. Keyboard shortcuts cover triage without a mouse."),
 ("Email deliverability troubleshooting", "Check SPF alignment, DKIM verification and DMARC reports when replies land in spam. Warm up new sending domains gradually. Bounce handling suppresses hard bounces automatically and flags the customer record. Dedicated IPs are available on Scale for high volume."),
 ("Ticket fields API and bulk operations", "Bulk update up to 1,000 tickets per API call for status, assignee and tags. Bulk jobs run asynchronously with a job ID to poll. CSV bulk import validates rows and reports per-row errors without partial commits."),
 ("Knowledge base authoring workflow", "Draft, review and publish articles with version history and scheduled publishing. Content gaps report searches with no results. Article feedback (helpful/not helpful) and deflection stats guide improvements. Import from Confluence, Notion or Google Docs."),
 ("Customer satisfaction and NPS surveys", "CSAT after resolution, CES after chat and quarterly NPS to account contacts. Survey branding matches your help centre. Detractor alerts notify account owners immediately. Benchmarks compare your scores with industry medians."),
 ("Routing by language and sentiment", "Language detection routes tickets to agents fluent in the customer's language across 40 supported locales. Sentiment scoring escalates negative tickets to senior agents. Skills-based routing combines language, product area and customer tier."),
 ("VIP customers and account tiers", "Mark organisations as VIP to apply priority SLAs, dedicated teams and proactive outreach. Account health scores combine ticket volume, CSAT and product usage. Executive escalation paths notify account owners on urgent VIP tickets."),
 ("Internal notes, mentions and side conversations", "Private notes with @mentions notify teammates without emailing the customer. Side conversations email external partners from within the ticket and thread replies back. Note templates standardise handoffs between shifts and regions."),
 ("Shift handover and follow-the-sun", "Handover summaries auto-generate open urgent tickets, SLA risks and waiting customers at shift end. Follow-the-sun routing moves queues between Berlin, Bengaluru and Santiago as business hours roll. On-call rotations integrate with PagerDuty."),
]
