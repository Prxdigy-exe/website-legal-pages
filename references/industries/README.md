# Industry Profiles

Read **one** file from this directory — the vertical the client is in. Each profile gives
the leaders whose policy *structure* is worth modelling (never their text), the clauses that
vertical needs which a generic template will not have, its regulatory landmines, and the
accessibility failures that recur on those sites specifically.

If the client straddles two, read both and merge. If none fit, use `generic.md`.

| File | Who it covers | The clause nobody else needs |
|---|---|---|
| `restaurants.md` | Restaurants, cafés, bars, catering, food trucks, ghost kitchens | Allergen and shared-surface disclaimer |
| `home-services.md` | HVAC, plumbing, electrical, roofing, landscaping, pest, cleaning, restoration | "An estimate is not a binding contract" + lien notice |
| `healthcare.md` | Medical, dental, therapy, chiropractic, medspa, telehealth | Website policy ≠ HIPAA Notice of Privacy Practices |
| `legal.md` | Law firms, solo practitioners, legal services | No attorney–client relationship; prior results |
| `real-estate.md` | Brokerages, agents, property management, appraisers | Fair Housing + MLS/IDX attribution |
| `fitness.md` | Gyms, studios, trainers, yoga, martial arts, sports clubs | Waiver + health-club auto-renewal statutes |
| `salon-spa.md` | Salons, barbers, spas, nail, lash, tattoo | Patch test, results-vary, before/after photo consent |
| `ecommerce.md` | Online stores, DTC brands, subscription boxes, marketplaces | Returns, pricing errors, FTC review rules |
| `professional-services.md` | Accounting, tax, consulting, marketing, staffing, IT | Not-professional-advice + GLBA for tax preparers |
| `automotive.md` | Dealers, repair shops, body, detailing, tire | Advertised-price fee disclosure; repair authorisation |
| `education.md` | Schools, tutoring, test prep, childcare, camps, edtech | COPPA and FERPA; photo consent for minors |
| `nonprofits.md` | Charities, foundations, churches, community organisations | Charitable solicitation registration; donor data sharing |
| `saas-agencies.md` | SaaS, software, dev shops, design and marketing agencies | DPA, sub-processor list, whether data trains AI |
| `hospitality.md` | Hotels, B&Bs, short-term rentals, tour operators, travel | Accessible-room reservation parity; junk-fee rule |
| `veterinary.md` | Vets, groomers, boarding, daycare, walkers, trainers | Emergency treatment authorisation and spending cap |
| `events-photography.md` | Photographers, videographers, planners, venues, florists | Copyright retention, model release, force majeure |
| `construction.md` | General contractors, commercial builders, subcontractors | Lien law; public-works portals pull in Section 508 |
| `insurance-financial.md` | Agencies, brokers, advisors, lenders, mortgage | GLBA model notice; FCRA credit-pull disclosure |
| `generic.md` | Anything else — shops, studios, trades, consultants | Minimum viable set, and when to promote to a specific profile |

## Why these are separate files

A BUILD run needs roughly 400 tokens of industry context. Keeping all nineteen profiles in
one file meant loading about 7,000 tokens to find it, on every single invocation. Splitting
them is worth roughly 6,000 tokens per run and costs nothing in quality.

## Adding a vertical

New profiles are welcome — see `CONTRIBUTING.md` at the repo root. Match the existing
shape: **Leaders to model**, **Distinctive clauses**, **Landmines**, **Accessibility**. Cite
a statute or a regulator where you assert a legal requirement, and add a row to the table
above.
