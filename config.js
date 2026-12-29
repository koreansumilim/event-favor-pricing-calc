/* ==========================================================================
   FavorTier — US Event Favor Tiered Pricing Calculator
   --------------------------------------------------------------------------
   Edit this file to change the site URL or the product / affiliate cards.
   No build step: GitHub Pages serves these files as-is.

   1) siteUrl       — canonical · og:url · og:image · share links
   2) promoCard     — 2-team Gumroad kit card (main CTA, below the tool)
   3) affiliateCard — Editor's tip inset right below the kit card (EverBee)
   4) listingLink   — tiny own-product text link in the footer (optional)
   5) Fee rates and policy live in app.js POLICY
      (Etsy: 6.5% transaction + $0.20 listing + 3% + $0.25 processing;
       Stripe: 2.9% + $0.30 — checked 2026-12-23)
   ========================================================================== */
window.FAVORTIER_CONFIG = {
  siteName: 'FavorTier — Event Favor Tiered Pricing Calculator',
  publisherName: 'KJI Studio',
  siteUrl: 'https://koreansumilim.github.io/event-favor-pricing-calc/',
  updated: '2026-12-23',

  /* Main CTA — 2-team Gumroad kit ($24.00) */
  promoCard: {
    enabled: true,
    kicker: 'Wedding & Event Favor Business Kit · US Edition',
    title: 'Need the full 6-tab Excel + 14-page US Letter Proof Approval, Invoice & 30 Client Scripts?',
    description: 'The Wedding & Event Favor Business Kit turns this calculator into a complete client workflow: tier pricing for 25 / 50 / 100 / 250+ units, a 14-page US Letter proof approval pack, invoice template and 30 client scripts.',
    bullets: ['6-tab Excel tracker', '14-page US Letter proof approval', 'Invoice + 30 client scripts', 'Tiers 25 / 50 / 100 / 250+'],
    ctaLabel: 'Get the Business Kit — $24',
    url: 'https://standby76.gumroad.com/l/us-event-favor-business-kit',
    note: 'One-time payment · Instant download · KJI Studio',
    rel: 'noopener sponsored'
  },

  /* Editor's tip inset — sits right below the kit card.
     Natural Etsy-seller tip + small gray affiliate disclosure (11px). */
  affiliateCard: {
    enabled: true,
    tag: "Editor's tip",
    question: 'Selling your favors on Etsy too?',
    text: 'EverBee shows search volume, competition and estimated revenue for Etsy keywords and tags right inside your browser — handy before you name your next listing.',
    ctaLabel: 'Try EverBee free →',
    url: 'https://www.everbee.io/?via=sumi',
    note: 'Affiliate link — we may earn a commission at no extra cost to you.',
    rel: 'sponsored noopener'
  },

  /* Tiny own-product text link (optional, footer only) */
  listingLink: {
    enabled: true,
    label: 'Also by KJI Studio: ListingPull Pro — export Etsy listings, hidden tags & reviews ($9.99) →',
    url: 'https://standby76.gumroad.com/l/listingpull-pro?utm_source=event-favor-pricing-calc',
    rel: 'noopener sponsored',
    cwsLabel: 'Install free on Chrome Web Store →',
    cwsUrl: 'https://chromewebstore.google.com/detail/jgbldlbfefhgninaphkdkghalpfinbem?utm_source=event-favor-pricing-calc'
  }
};
