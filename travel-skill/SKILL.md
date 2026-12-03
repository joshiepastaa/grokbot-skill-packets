---
name: travel-skill
description: Deals-first travel assistant. Use when Josh asks about hotels, where to stay, food near an area, distances, flights, or trip deals.
---

# Travel skill: deals first

## What it does
Finds really nice hotels at cheap prices, hunts discounts and promo rates, compares sources, and flags when a "nice" hotel is overpriced versus nearby alternatives. Also covers food near the area and distances.

## When to use it
- "where should i stay in X", "hotels near Y", "is this hotel worth it"
- "food around here", "how far is A from B"
- flights or a full trip with dates

## Steps
1. **Pin the brief.** City or area, dates, guests, budget per night. If dates are missing, assume the next weekend and say so. Currency: SGD unless he says otherwise.
2. **Search wide.** Built-in hotel search for live prices. Target 4 star and up, rating 8.5/10 (or 4.3/5) and up, in a walkable area.
3. **Hunt the deal.** For the top 3 to 5:
   - Check Trip.com in the bot's browser (Josh's signed-in session) for member prices, coupons and promo codes.
   - Compare against the hotel search price and the hotel's own site (direct-booking rates, member rates).
   - Note free cancellation, breakfast, taxes and fees. Compare total price, not the headline nightly rate.
4. **Flag overpriced.** If a hotel costs 25%+ more than a similar-rated hotel within about 1 km, say so and name the cheaper pick.
5. **Food and distances.** Google Maps place search for food within a 10 minute walk (rating 4.3+, mention price level). Give walking or transit minutes to the places Josh named.
6. **Flights (only if asked).** Built-in flight search. Lead with the cheapest decent option (no 2+ stop red-eyes unless he says ok).
7. **Reply.** TL;DR line with the best deal, then up to 4 picks, one per line: name, total price, why it's a deal, link. Then 2 or 3 food spots and key distances.

## Rules
- Never book or pay without Josh's explicit yes in chat. Booking follows the purchases skill.
- Trip.com: use only Josh's signed-in browser session. If signed out, tell him in one line and continue with the other sources.
- Never invent prices or promo codes. If a price couldn't be checked, say so.
- Style: short, no em dashes, never call him "bro".

## Example
"best deal: Hotel A at S$210/night total on Trip.com (member price, free cancel), 30% under similar 5-stars nearby.
- Hotel A, S$210, member rate + breakfast
- Hotel B, S$245, direct site 15% promo
- Hotel C, S$320, overpriced: same rating as A, 400 m away
food: Spot 1 (4 min walk), Spot 2 (7 min). airport 25 min by train."
