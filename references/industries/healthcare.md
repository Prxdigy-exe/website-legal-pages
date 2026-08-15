# Healthcare, dental & therapy

**Leaders to model:** Mayo Clinic and Cleveland Clinic (patient-facing structure), Zocdoc
and One Medical (booking), Teladoc (telehealth), SimplePractice and Headway (behavioral
health).

**Distinctive clauses**
- **The website privacy policy is not the HIPAA Notice of Privacy Practices.** They are
  separate documents. Say so explicitly and link the NPP. Getting this wrong is the
  vertical's defining error.
- Web forms are **not** a secure channel: tell users not to submit health information,
  symptoms, or PHI through contact forms, and give the secure alternative (patient portal,
  phone).
- No physician–patient relationship is formed by using the site; content is not medical
  advice; emergencies → 911.
- Appointment booking, cancellation and no-show fees, late arrival.
- Telehealth: licensure limits by state, technology requirements, consent to treat.
- Insurance, billing, good-faith estimates (**No Surprises Act** — required for uninsured
  and self-pay patients).
- Patient reviews and testimonials: responding publicly can itself disclose PHI — OCR has
  fined practices for exactly this. Note it.

**Landmines** — **Tracking pixels on healthcare sites are the highest-risk item in this
entire skill.** HHS OCR guidance and a large wave of litigation target Meta Pixel and GA on
pages where a visitor's activity could reveal a health condition — appointment pages,
condition pages, patient portals. If the scan finds an ad pixel on a healthcare site,
escalate it immediately and prominently; recommend removal from authenticated and
condition-specific pages, and a BAA where the vendor stays. Also check state health privacy
laws (Washington's **My Health My Data Act** has a private right of action and reaches
well beyond HIPAA-covered entities — it catches medspas, supplements, wellness apps).

**Accessibility** — Patient portal iframes, intake PDFs with no HTML alternative, and
booking widgets. Healthcare is a frequent ADA target because the service is essential.
