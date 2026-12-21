# PRD: Save for Later Wishlist with Price-Drop Alerts

| Field | Value |
|---|---|
| Document status | Draft |
| Version | 0.1 |
| Date | 2026-12-18 |
| Author | Prepared by Claude for the requester |
| Sources | prompt |

## 1. Overview
Add a "Save for later" wishlist to the ecommerce site. Logged-in users can save products to a personal wishlist and get an email when the price of a saved product drops. Guests who try to save a product are prompted to sign up or log in, which turns the wishlist into a way to get more people to register.

## 2. Problem Statement
Shoppers who find products they are interested in but are not ready to buy have no way to keep track of them on the site, so they leave and may not come back. The business also has no signal of purchase intent it can act on, such as telling the shopper when the price falls. Guests have no strong reason to create an account. (The prompt does not describe the current pain point; this statement is inferred from the feature request.)

## 3. Goals and Success Metrics
| Goal | Metric | Target | Source |
|---|---|---|---|
| Let logged-in users keep products for later | % of active logged-in users with 1 or more wishlist items | To be agreed (proposed: 15% within 90 days of launch) | inferred |
| Bring users back with price-drop alerts | Click-through rate of price-drop emails | To be agreed (proposed: 10% or more) | inferred |
| Turn alerts into sales | Conversion rate from price-drop email click to order within 7 days | To be agreed (proposed: 5% or more) | inferred |
| Get more guests to sign up | Guest sign-up rate from the wishlist prompt | To be agreed (proposed: 8% of prompts shown) | inferred |

### Non-Goals
- Wishlists that guests can use without an account (guests are nudged to sign up instead).
- Shared, public or gift-registry wishlists.
- Alerts for anything other than price drops, such as back-in-stock alerts (see Open Questions).
- Push notifications and SMS; email is the only alert channel in this release.

## 4. Stakeholders and Personas
| Persona / Stakeholder | Description | Key needs |
|---|---|---|
| Logged-in shopper | Registered customer browsing the site | Save products quickly, view and manage the wishlist, hear about price drops |
| Guest shopper | Visitor without an account or not logged in | Understand the benefit of saving and sign up with little effort, without losing the product they wanted to save |
| Product owner / ecommerce team | Owns the site roadmap | Higher engagement, sign-ups and conversion |
| Marketing / CRM team | Owns customer email | Price-drop emails that are on brand, comply with consent rules and can be measured |
| Customer support | Handles customer queries | Clear rules to explain alert behaviour and unsubscribing |

## 5. Scope
### In Scope
- A "Save for later" control on product listing and product detail pages (from prompt: "save products"; placement inferred).
- A wishlist page where logged-in users can view and remove saved products and move them to the cart.
- Detecting price drops on saved products and sending email alerts to logged-in users.
- Email preference controls (opt in or out of price-drop alerts) and unsubscribe.
- A sign-up / log-in prompt for guests who try to save a product, with the product saved automatically once they finish.

### Out of Scope
- Guest wishlists stored in cookies or local storage (the prompt says guests should be nudged to sign up).
- Multiple named wishlists per user (could be considered later).
- Price-drop alerts on products that are not in the wishlist.
- Native mobile app support (unless the app already shares the web account; see Open Questions).

## 6. User Stories and Acceptance Criteria
**US-001: Save a product for later** (Must · prompt)
As a logged-in shopper, I want to save a product to my wishlist so that I can come back to it later without searching again.
- *Given* I am logged in and viewing a product, *when* I select "Save for later", *then* the product is added to my wishlist and the control changes to a "Saved" state.
- *Given* the product is already in my wishlist, *when* I select the "Saved" control, *then* the product is removed from my wishlist and the control goes back to "Save for later".
- *Given* my wishlist has reached the maximum number of items, *when* I try to save another product, *then* I see a message explaining the limit and the product is not added.

**US-002: View and manage my wishlist** (Must · inferred)
As a logged-in shopper, I want to see all my saved products in one place so that I can compare them, remove them or buy them.
- *Given* I have saved products, *when* I open my wishlist, *then* I see each product's name, image, current price, availability and the price at the time I saved it.
- *Given* I am on my wishlist, *when* I select "Move to cart" on an in-stock item, *then* it is added to my cart and stays in or leaves the wishlist according to BR-006.
- *Given* a saved product has been discontinued or is out of stock, *when* I view my wishlist, *then* the item is shown as unavailable and "Move to cart" is disabled.
- *Given* my wishlist is empty, *when* I open it, *then* I see an empty-state message with a link to continue shopping.

**US-003: Get an email when a saved product's price drops** (Must · prompt)
As a logged-in shopper, I want an email when the price of a product in my wishlist drops so that I can buy it at a better price.
- *Given* I have opted in to price-drop alerts and a saved product's price falls by at least the minimum threshold, *when* the price change is detected, *then* I receive one email showing the product, the old price, the new price and a link to the product.
- *Given* the price drops but by less than the minimum threshold, *when* the change is detected, *then* no email is sent.
- *Given* I have opted out of price-drop alerts, *when* a saved product's price drops, *then* no email is sent.
- *Given* several of my saved products drop in price on the same day, *when* alerts are sent, *then* I receive them according to the frequency rule in BR-004 and not one email per product.

**US-004: Guest is nudged to sign up when saving** (Must · prompt)
As a guest shopper, I want to be told why I should sign up when I try to save a product so that I can decide to create an account and keep the product.
- *Given* I am not logged in, *when* I select "Save for later", *then* I see a prompt explaining the benefits (saved items across devices, price-drop alerts) with options to sign up or log in.
- *Given* I complete sign-up or log-in from the prompt, *when* I return to the page, *then* the product I tried to save is in my wishlist and I see a confirmation.
- *Given* I dismiss the prompt, *when* I continue browsing, *then* nothing is saved and I can keep shopping without being blocked.

**US-005: Manage price-drop alert preferences** (Must · inferred)
As a logged-in shopper, I want to control whether I get price-drop emails so that I only receive emails I want.
- *Given* I am in my account settings, *when* I turn price-drop alerts off, *then* no further price-drop emails are sent to me.
- *Given* I receive a price-drop email, *when* I select the unsubscribe link, *then* I am unsubscribed from price-drop alerts without having to log in.

**US-006: Wishlist works across devices** (Should · inferred)
As a logged-in shopper, I want my wishlist on every device I log in on so that I can save on mobile and buy on desktop.
- *Given* I saved a product on one device, *when* I log in on another device, *then* the same product appears in my wishlist.
- *Given* I removed a product on one device, *when* I open my wishlist on another device, *then* the product no longer appears.

## 7. Functional Requirements
| ID | Requirement | Priority | Related story | Source |
|---|---|---|---|---|
| FR-001 | The system shall display a "Save for later" control on each product detail page. | Must | US-001 | prompt |
| FR-002 | The system shall display a "Save for later" control on each product tile in product listing and search results pages. | Should | US-001 | inferred |
| FR-003 | The system shall add the product to the logged-in user's wishlist when the user selects "Save for later". | Must | US-001 | prompt |
| FR-004 | The system shall show a "Saved" state on the control for products already in the logged-in user's wishlist. | Must | US-001 | inferred |
| FR-005 | The system shall remove the product from the wishlist when the user selects the "Saved" control or "Remove" on the wishlist page. | Must | US-001, US-002 | inferred |
| FR-006 | The system shall prevent duplicate entries of the same product (and variant) in a user's wishlist. | Must | US-001 | inferred |
| FR-007 | The system shall limit each wishlist to a configurable maximum number of items (proposed default: 100) and show a message when the limit is reached. | Should | US-001 | inferred |
| FR-008 | The system shall provide a wishlist page, reachable from the account menu and site header, listing all saved products. | Must | US-002 | inferred |
| FR-009 | The system shall show for each wishlist item the product name, image, current price, availability and the price when it was saved. | Must | US-002 | inferred |
| FR-010 | The system shall let the user add an in-stock wishlist item to the cart from the wishlist page. | Should | US-002 | inferred |
| FR-011 | The system shall mark discontinued or out-of-stock wishlist items as unavailable and disable "Move to cart" for them. | Must | US-002 | inferred |
| FR-012 | The system shall store wishlists against the user account so they are the same on every device the user logs in on. | Should | US-006 | inferred |
| FR-013 | The system shall detect when the selling price of a wishlisted product (or saved variant) drops below the last price used as the alert baseline. | Must | US-003 | prompt |
| FR-014 | The system shall send a price-drop email to each opted-in user who has the product in their wishlist when the drop meets the minimum threshold in BR-003. | Must | US-003 | prompt |
| FR-015 | The price-drop email shall include the product name, image, previous price, new price, and a link to the product page. | Must | US-003 | inferred |
| FR-016 | The system shall combine multiple price drops for the same user into a single email according to BR-004. | Should | US-003 | inferred |
| FR-017 | The system shall not send a price-drop email for a product the user has removed from the wishlist or that is out of stock. | Must | US-003 | inferred |
| FR-018 | The system shall let logged-in users opt in to or out of price-drop emails in their account settings. | Must | US-005 | inferred |
| FR-019 | Every price-drop email shall contain a one-click unsubscribe link that works without logging in. | Must | US-005 | inferred |
| FR-020 | The system shall show guests a sign-up / log-in prompt explaining the wishlist benefits when they select "Save for later". | Must | US-004 | prompt |
| FR-021 | The system shall add the product the guest tried to save to their wishlist automatically after they complete sign-up or log-in from the prompt. | Must | US-004 | inferred |
| FR-022 | The system shall let guests dismiss the prompt and keep browsing without saving the product. | Must | US-004 | inferred |
| FR-023 | The system shall record analytics events for: product saved, product removed, guest prompt shown, guest prompt converted, price-drop email sent, opened and clicked, and wishlist item purchased. | Should | US-001, US-003, US-004 | inferred |

## 8. Non-Functional Requirements
| ID | Category | Requirement (measurable) | Priority | Source |
|---|---|---|---|---|
| NFR-001 | Performance | Saving or removing a product shall complete and update the control within 500 ms at the 95th percentile. | Should | inferred |
| NFR-002 | Performance | The wishlist page with up to 100 items shall load within 2 s at the 95th percentile. | Should | inferred |
| NFR-003 | Timeliness | Price-drop emails shall be sent within 24 hours of the price change being published. | Should | inferred |
| NFR-004 | Security | Wishlist read and write operations shall only be allowed for the authenticated owner of the wishlist. | Must | inferred |
| NFR-005 | Privacy / Compliance | Price-drop emails shall only be sent to users with valid marketing or alert consent, and shall follow applicable email and data-protection rules (for example GDPR, CAN-SPAM). Unsubscribes shall take effect within 24 hours. | Must | inferred |
| NFR-006 | Accessibility | The save control, guest prompt and wishlist page shall meet WCAG 2.1 AA, including keyboard operation and screen-reader labels that announce saved / not saved state. | Must | inferred |
| NFR-007 | Scalability | Price-drop processing shall handle a single price change on a product saved by up to 100,000 users without delaying other email traffic. | Should | inferred |
| NFR-008 | Availability | Wishlist functions shall have 99.9% monthly availability, and a wishlist outage shall not stop browsing, cart or checkout. | Should | inferred |
| NFR-009 | Email deliverability | Price-drop emails shall be sent through the existing email service with standard sender authentication (SPF, DKIM, DMARC). | Should | inferred |

## 9. User / System Flow
```mermaid
flowchart TD
    A[Shopper selects Save for later] --> B{Logged in?}
    B -- Yes --> C[Add product to wishlist]
    C --> D[Show Saved state]
    B -- No --> E[Show sign-up / log-in prompt]
    E -- Dismiss --> F[Continue browsing, nothing saved]
    E -- Sign up or log in --> G[Account created / authenticated]
    G --> C
    H[Product price changes] --> I{Price dropped by threshold?}
    I -- No --> J[No action]
    I -- Yes --> K[Find users with product in wishlist]
    K --> L{User opted in and item in stock?}
    L -- No --> J
    L -- Yes --> M[Queue alert, apply frequency rule]
    M --> N[Send price-drop email]
    N --> O[User clicks through to product page]
```

## 10. Data and Integrations
| Entity / System | Description | Direction / Notes |
|---|---|---|
| Wishlist item | Link between a user and a product (and variant), with date saved and price when saved / last alerted price | Read/write by the site |
| User account and authentication | Existing customer accounts, sign-up and log-in | Read; sign-up flow must return the user to the original page with a pending save |
| Product catalogue | Product name, images, variants, availability | Read |
| Pricing service | Current selling price and price change events | Read; needs change events or a regular price comparison |
| Email service / CRM | Sends price-drop emails and manages unsubscribes | Write (send requests), read (consent / unsubscribe status) |
| Consent / preference store | User's alert and marketing preferences | Read/write |
| Analytics | Event tracking for success metrics | Write |

## 11. Business Rules
- **BR-001**: Only logged-in users can have a wishlist; guests are shown the sign-up prompt instead (prompt).
- **BR-002**: A price drop means the customer-facing selling price falls below the alert baseline, which is the price when the item was saved or, after an alert, the price last alerted (inferred).
- **BR-003**: An alert is sent only when the drop is at least a minimum threshold (proposed: 5% or more of the baseline price) to avoid emails for trivial changes (inferred).
- **BR-004**: A user receives at most one price-drop email per day; multiple drops on the same day are combined in one email (inferred).
- **BR-005**: No further alert is sent for the same product unless the price drops again below the last alerted price (inferred).
- **BR-006**: Moving an item to the cart keeps it in the wishlist until the order is placed, then removes it (inferred; to be confirmed).
- **BR-007**: Whether temporary promotions, coupon-only prices or member-only prices count as price drops is to be decided (see Open Questions).

## 12. Assumptions
- The site already has user accounts, a sign-up / log-in flow and a transactional or marketing email service that this feature can use.
- Price-drop alerts are opt-in by default for new wishlist users, subject to legal review of consent rules in each market. This could equally be opt-out; see Open Questions.
- Products with variants (size, colour) are saved at the variant level when a variant is selected, otherwise at the product level.
- All priorities, metric targets, thresholds, limits and NFR targets are inferred from the brief prompt and are proposals for review.
- Email is the only alert channel for this release.
- The site serves a single currency per user, so price comparisons are made in that currency.

## 13. Dependencies and Constraints
- Access to price change events or a pricing data feed from the pricing / catalogue system.
- Email service capacity and templates; CRM / marketing team sign-off on email design and content.
- Legal / privacy review of consent and unsubscribe handling for each market served.
- The sign-up and log-in flow must support returning the user to the original page and completing a pending save.

## 14. Risks
| Risk | Impact | Likelihood | Mitigation |
|---|---|---|---|
| Too many alert emails lead to unsubscribes or spam complaints | High | Med | Minimum threshold (BR-003), daily cap (BR-004), easy unsubscribe |
| Sending alerts without valid consent breaches regulations | High | Low | Consent check before every send (NFR-005), legal review |
| Price data errors (for example a temporary mispricing) trigger wrong alerts | Med | Med | Recheck price at send time; skip if price has gone back up |
| Pushy guest prompt hurts the browsing experience and conversion | Med | Med | Dismissible prompt (FR-022), A/B test wording and design |
| Large sales events trigger very high email volume at once | Med | Med | Queue and throttle sending (NFR-007) |

## 15. Open Questions
| # | Question | Why it matters | Owner (if known) |
|---|---|---|---|
| 1 | What counts as a price drop: any decrease, a minimum percentage or amount, and do promotions, coupons and member prices count? | Defines FR-013, BR-002, BR-003 and BR-007 | Product owner |
| 2 | Should price-drop alerts be opt-in or opt-out, and what consent rules apply in our markets? | Legal compliance and reach of the feature | Legal / CRM |
| 3 | How often should alerts be sent (immediately, daily digest, weekly)? | Defines BR-004 and NFR-003 | Product owner / CRM |
| 4 | What is the "nudge" for guests: a modal, inline message, or banner, and should it also appear outside the save action? | Shapes FR-020 and the UX design | Product owner / UX |
| 5 | Should guests be able to save temporarily (on their device) and have those items moved to their account after sign-up? | Could raise conversion but is currently out of scope | Product owner |
| 6 | Should back-in-stock alerts be included now or later? | Affects scope and email volume | Product owner |
| 7 | Is there a mobile app that must show the same wishlist? | Affects scope and dependencies | Product owner / Engineering |
| 8 | Are the proposed success targets (Section 3) and NFR targets (Section 8) acceptable? | Needed to measure launch success and plan capacity | Product owner / Engineering |
| 9 | Should an item leave the wishlist once purchased (BR-006)? | Affects wishlist behaviour and analytics | Product owner |
| 10 | Is there a launch date or target release? | Needed for planning | Product owner |

## 16. Traceability
| Source | Requirements derived |
|---|---|
| prompt | US-001, US-003, US-004, FR-001, FR-003, FR-013, FR-014, FR-020, BR-001 |
| inferred | US-002, US-005, US-006, FR-002, FR-004 to FR-012, FR-015 to FR-019, FR-021 to FR-023, NFR-001 to NFR-009, BR-002 to BR-007 |

## Appendix: Glossary
| Term | Definition |
|---|---|
| Wishlist / Save for later | A per-user list of products the user has saved to look at or buy later |
| Price drop | A fall in a product's customer-facing selling price below the alert baseline (see BR-002) |
| Alert baseline | The price a later price is compared against: price when saved, or the last price alerted |
| Guest | A visitor who is not logged in |
| Nudge | A prompt encouraging a guest to sign up or log in |
| MoSCoW | Must / Should / Could / Won't priority scheme |
