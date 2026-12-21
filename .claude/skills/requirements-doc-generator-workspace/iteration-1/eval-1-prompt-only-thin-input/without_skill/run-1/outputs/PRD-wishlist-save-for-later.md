# PRD: "Save for Later" Wishlist with Price-Drop Alerts

| Field | Value |
|---|---|
| Status | Draft v0.1 |
| Date | 2026-12-18 |
| Owner | TBD (Product) |
| Stakeholders | Engineering, Design, Marketing/CRM, Data/Analytics, Legal/Privacy |

> **Note:** The input for this PRD was a short description. Statements marked **[Assumption]** have not been confirmed. Check them before the PRD is approved. Open questions are listed in Section 12.

---

## 1. Summary

We will add a "Save for Later" wishlist to the ecommerce site. Logged-in users can save products to a personal wishlist. When the price of a saved product drops, they get an email. Guests who try to save a product will see a prompt to sign up or log in. After they do, the product they tried to save is added to their new wishlist.

## 2. Problem Statement

- Shoppers who are interested but not ready to buy have no simple way to come back to a product later. Many of them leave and do not return.
- Price is a common reason people delay a purchase. Today we cannot tell them when a product they want gets cheaper.
- Guests have little reason to create an account, so we cannot re-engage them later.

## 3. Goals and Non-Goals

### Goals
1. Let logged-in users save, view and remove products on a persistent wishlist that works across devices.
2. Send an email when the price of a saved product drops, to bring users back and drive purchases.
3. Get more guests to create accounts by asking them to sign up at the moment they try to save a product.

### Non-Goals (v1)
- Multiple or named wishlists (for example "Birthday" or "Home").
- Sharing wishlists publicly or as gift registries.
- Back-in-stock alerts. **[Assumption]** These are a likely v2 feature.
- Push or SMS notifications. v1 is email only.
- Saving wishlists for guests in local storage without an account. Guests are prompted to sign up instead.
- Target prices set by the user (for example "alert me when it is under $50").

## 4. Success Metrics

| Metric | Type | Target **[Assumption]** |
|---|---|---|
| % of active logged-in users with 1 or more saved items (30 days) | Adoption | 15% within 90 days of launch |
| Price-drop email open rate / click-through rate | Engagement | 35% open / 8% CTR or better |
| Conversion rate of wishlisted items (purchased within 30 days of saving) | Revenue | Baseline in month 1, then +10% |
| Revenue attributed to price-drop emails | Revenue | Tracked; target set after baseline |
| Guest-to-signup conversion from wishlist prompt | Acquisition | 10% or more of prompt impressions |
| Unsubscribe rate on price-drop emails | Guardrail | Below 0.5% per send |
| Product page / listing page load time (p95) | Guardrail | Under +50 ms regression |

## 5. Users and Personas

- **Logged-in shopper ("Browser Bella"):** Compares options across sessions and devices. Wants to keep track of items and buy when the timing or price is right.
- **Deal-seeker ("Discount Dan"):** Waits for sales. Gets a lot of value from price-drop alerts.
- **Guest shopper ("New Nina"):** First-time or anonymous visitor. Would create an account if it gives her something useful right away.

## 6. User Stories

| ID | As a... | I want to... | So that... | Priority |
|---|---|---|---|---|
| US-1 | logged-in user | save a product from the product page or a listing card | I can find it again later | Must |
| US-2 | logged-in user | see all my saved products in one place | I can review and buy them | Must |
| US-3 | logged-in user | remove a product from my wishlist | my list stays relevant | Must |
| US-4 | logged-in user | move a saved product into my cart | I can buy it quickly | Must |
| US-5 | logged-in user | get an email when a saved product's price drops | I can buy at a better price | Must |
| US-6 | logged-in user | turn price-drop emails off (globally or per item) | I only get alerts I want | Must |
| US-7 | guest | be prompted to sign up/log in when I tap "Save" | I understand why an account helps | Must |
| US-8 | guest who just signed up | have the item I tried to save already on my wishlist | I don't have to find it again | Must |
| US-9 | logged-in user | see that a product is already saved (filled heart) | I don't save it twice | Must |
| US-10 | logged-in user | see the current price and any drop since I saved it on the wishlist page | I can spot deals | Should |
| US-11 | logged-in user | see when a saved item is out of stock or discontinued | I know what's available | Should |

## 7. Functional Requirements

### 7.1 Saving and Removing Items
- **FR-1:** Show a "Save for later" control (heart icon plus accessible label) on product detail pages (PDP), product listing/search cards and the cart (as "Move to wishlist").
- **FR-2:** For a logged-in user, tapping the control saves the item right away (optimistic UI), changes the icon to its filled state and shows a short confirmation ("Saved to your wishlist", with a link to view it).
- **FR-3:** Tapping a filled icon removes the item and shows an "Undo" option for about 5 seconds.
- **FR-4:** Items are saved at the **variant** level (size/color) when a variant is selected. If none is selected, save at the product level. **[Assumption]**
- **FR-5:** Saving is idempotent. Saving an item that is already saved does not create a duplicate.
- **FR-6:** Record the **price at time of saving** (in the user's currency) for each wishlist entry.
- **FR-7:** Maximum wishlist size: 200 items. **[Assumption]** Show a clear message when the limit is reached.

### 7.2 Wishlist Page
- **FR-8:** Add a "Wishlist" page in the account area, linked from the site header (heart icon with item count) and the account menu.
- **FR-9:** Each entry shows: image, name, selected variant, current price, original saved price, a price-drop badge ("Now $X less" / "-15%") when applicable, stock status, "Add to cart" and "Remove".
- **FR-10:** Default sort is most recently saved. Optional sorts: price-drop size, price low to high.
- **FR-11:** Out-of-stock items stay on the list with an "Out of stock" label and a disabled "Add to cart". Discontinued items show "No longer available" and can be removed.
- **FR-12:** Empty state: explain the feature and link to browsing or recommendations.
- **FR-13:** The wishlist persists server-side and syncs across devices and sessions.

### 7.3 Guest Sign-Up Nudge
- **FR-14:** When a guest taps "Save", show a modal or bottom sheet: "Create a free account to save items and get price-drop alerts", with **Sign up**, **Log in** and **Not now** options. Social login is offered if the site already supports it.
- **FR-15:** Store the item the guest tried to save as a "pending save" (session/local storage). After sign-up or login completes, add it to the wishlist automatically and show a confirmation.
- **FR-16:** After auth completes, return the user to the page they started from.
- **FR-17:** "Not now" closes the prompt. Do not show the modal again in the same session after it has been dismissed twice. Later taps show a lighter inline tooltip. **[Assumption]**
- **FR-18:** Optional (Should): a small banner on the PDP for guests, "Sign in to save this item and get notified of price drops". This should be A/B tested.

### 7.4 Price-Drop Detection
- **FR-19:** A price-drop event happens when an item's **current sale price** (including active promotions shown on the PDP, excluding cart-level coupon codes) falls below the **reference price**.
- **FR-20:** Reference price = the lower of (a) the price at time of saving and (b) the price in the last alert sent for that entry. This stops repeat alerts for the same drop.
- **FR-21:** Minimum threshold to trigger an alert: the drop is **5% or more, or $5 or more** (whichever is smaller). **[Assumption, configurable]**
- **FR-22:** Do not alert for items that are out of stock or discontinued.
- **FR-23:** Prices are evaluated event-driven from the pricing/catalog service (price-change events), with a daily batch reconciliation as a fallback. **[Assumption]**
- **FR-24:** Prices are compared in the user's site currency/region. Changes caused only by FX movement do not trigger alerts.

### 7.5 Price-Drop Email
- **FR-25:** Send a transactional/triggered email through the existing email service provider (ESP).
- **FR-26:** Batch alerts per user: at most **one price-drop email per user per 24 hours**. A single email can list several dropped items. **[Assumption]**
- **FR-27:** Email content: subject (for example "Price drop on an item you saved"), product image, name, variant, old price, new price, savings amount/percentage, stock status, a CTA deep-link to the PDP (with UTM parameters) and a link to the full wishlist.
- **FR-28:** Re-check the price and stock right before sending. Do not send if the drop no longer applies.
- **FR-29:** Every email includes a one-click unsubscribe from price-drop alerts and a link to notification preferences.
- **FR-30:** Respect the user's marketing consent and regional rules (see Section 9). Users without the required consent do not receive alerts. When they save their first item, offer them an opt-in.

### 7.6 Preferences
- **FR-31:** Add a "Price-drop alerts" setting (global on/off) in account notification preferences.
- **FR-32:** Per-item alert toggle on the wishlist page (Should).
- **FR-33:** Default state: on for users who have the required consent. Otherwise off, with a prompt to opt in. **[Assumption; confirm with Legal]**

### 7.7 Analytics / Tracking
- **FR-34:** Track these events: `wishlist_add`, `wishlist_remove`, `wishlist_view`, `wishlist_add_to_cart`, `guest_save_prompt_shown`, `guest_save_prompt_action` (signup/login/dismiss), `pending_save_completed`, `price_drop_detected`, `price_drop_email_sent/opened/clicked`, `price_drop_unsubscribe`, and purchases attributed to the wishlist or the email.

### 7.8 Admin / Ops
- **FR-35:** Feature flags for the wishlist, guest nudge and price-drop emails, each controllable separately.
- **FR-36:** Configuration for the alert threshold, frequency cap and max wishlist size, changeable without a deploy.
- **FR-37:** Internal reporting: most-wishlisted products (useful input for merchandising and pricing).

## 8. Non-Functional Requirements

- **Performance:** Add/remove API p95 under 200 ms. Wishlist page loads under 1.5 s (p95) for 50 items. Showing saved-state on listing pages must not cause an N+1 call pattern (batch lookup).
- **Scalability:** Price-change processing must handle catalog-wide sale events (for example Black Friday, when 100% of SKUs change) without delaying email sends by more than 4 hours.
- **Reliability:** Email delivery is at-least-once with dedupe so the same drop never sends twice. Failed sends are retried with backoff.
- **Accessibility:** WCAG 2.1 AA. The heart toggle has `aria-pressed` and a descriptive label. The modal is keyboard-navigable and traps focus.
- **Responsive:** Works on mobile web, desktop and native apps, if applicable. **[Assumption: web first]**
- **Security:** Wishlist endpoints require authentication. Users can only read or change their own wishlist. Add rate limiting on add/remove.
- **Localization:** Prices and currencies localized. Email templates translatable.

## 9. Privacy, Compliance and Legal

- Price-drop emails may count as **marketing** communications in some regions (GDPR/ePrivacy in the EU/UK, CASL in Canada). In the US, CAN-SPAM requires an unsubscribe. **Legal must decide** whether the emails are transactional or marketing, and which consent is required.
- Wishlist data is personal data. It must be included in data-export (DSAR) and account-deletion flows.
- Data retention: wishlist entries are kept while the account is active. Deleted together with the account.

## 10. UX / Design Notes

- Heart icon placement: top-right of product cards and next to "Add to cart" on the PDP.
- Header wishlist icon with a count badge.
- Guest modal copy should focus on the benefit ("Never miss a price drop") and keep the sign-up form short (email + password, or social login).
- Wishlist page: grid on desktop, list on mobile. Show price-drop badges clearly.
- Design deliverables needed: PDP/listing states (default, saved, loading), guest modal, wishlist page (populated, empty, out-of-stock), email template, preferences UI.

## 11. Dependencies and Technical Considerations

- **Auth service:** Needed for the guest-to-account flow and resuming the pending save after login.
- **Catalog/Pricing service:** Must publish price-change events (or expose a feed) that includes the effective customer-facing price.
- **Inventory service:** Stock status for display and for suppressing alerts.
- **ESP / CRM:** Triggered email template, consent records, unsubscribe handling.
- **Analytics platform:** Event schema updates.
- **Data model (proposed):** `wishlist_item(id, user_id, product_id, variant_id, saved_price, currency, saved_at, alerts_enabled, last_alert_price, last_alert_at)`. Unique on `(user_id, product_id, variant_id)`.

## 12. Open Questions

1. Should guests be able to save items locally without an account, or must they sign up? (This PRD assumes they must sign up.)
2. Is saving at the variant level required? How do we handle a price drop on one variant but not another?
3. What counts as a "price drop": list price, sale price, member price, or prices that include coupons?
4. Are price-drop emails transactional or marketing for consent purposes? What should the default opt-in state be by region?
5. What are the final alert threshold and frequency cap?
6. Do we also want back-in-stock and low-stock alerts in v1?
7. Is a native app in scope? If so, should we add push notifications later?
8. Should wishlist data feed into recommendations or retargeting? (This has privacy implications.)

## 13. Risks and Mitigations

| Risk | Mitigation |
|---|---|
| Email fatigue / unsubscribes | Frequency cap, minimum threshold, batching, per-item controls |
| Sitewide sales overload the alert pipeline | Queue-based processing, batching, load testing before peak season |
| The guest modal feels pushy and hurts conversion | A/B test, dismiss limits, lighter fallback nudge |
| Price flapping (drop, then back up, then drop again) causes confusing alerts | Reference-price logic (FR-20), re-check before send (FR-28) |
| Consent mistakes create legal exposure | Legal review, consent gating, regional rules |

## 14. Release Plan **[Assumption]**

1. **Phase 1 (MVP):** Save/remove, wishlist page, guest nudge with pending save, analytics. Internal dogfood, then 10% of users, then 100%.
2. **Phase 2:** Price-drop detection and emails behind a flag, rolled out to 10%, 50%, then 100% while watching unsubscribe and deliverability metrics.
3. **Phase 3 (future):** Back-in-stock alerts, multiple lists, sharing, push notifications, target-price alerts.

## 15. Acceptance Criteria (Key)

- **AC-1:** Given a logged-in user on a PDP, when they tap the heart, the item appears on their wishlist on any device within 5 seconds and the heart shows as filled.
- **AC-2:** Given a guest who taps the heart, when they complete sign-up, they return to the same page and the item is on their wishlist.
- **AC-3:** Given a wishlisted item saved at $100 with alerts on and consent given, when its price changes to $90, the user receives one email within 4 hours showing $100 and $90 and a working deep-link.
- **AC-4:** Given the same item drops again to $89 the same day, no second email is sent within 24 hours. Given it then drops to $80 the next day, a new email is sent.
- **AC-5:** Given a user who unsubscribes from price-drop alerts, they receive no further price-drop emails, and their wishlist stays the same.
- **AC-6:** Given an out-of-stock item whose price drops, no alert is sent.
- **AC-7:** Deleting an account removes all of its wishlist data.
