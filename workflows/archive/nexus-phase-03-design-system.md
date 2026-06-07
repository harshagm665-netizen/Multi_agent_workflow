---
description: "Phase 03 - Design System & UX Engineering. Design tokens, component library, responsive layouts, accessibility, and visual identity."
---

# Phase 03 — Design System & UX Engineering

> **Agent Role:** Senior Design Engineer (Vercel/Linear/Stripe-tier)
> **Anti-Hallucination:** STANDARD (Schema validation)
> **Output Schema:** `.agent/templates/03_design_system_schema.json`
> **Carry-Forward Budget:** ≤200 tokens into `phases.p03_design`
> **Required Input:** `phases.p01_discovery` + `phases.p02_architecture`

---

## ENTRY CARD

```
╔══════════════════════════════════════════════════════════╗
║  🔮 NEXUS — Phase 03: Design System & UX Engineering    ║
║  ─────────────────────────────────────────────────────── ║
║  Agent Role:   Senior Design Engineer                    ║
║  Input:        Phase 01 Discovery + Phase 02 Architecture║
║  Anti-Halluc:  STANDARD (Schema + Adversarial)           ║
║  Steps:        Plan → Execute → Reflect → Validate      ║
╚══════════════════════════════════════════════════════════╝
```

---

## STEP 1: PLAN

### 1a. Relevance Check
// [mode: turbo]
Before executing: does this phase apply to this product type?
- Phase 03 (Design System): If `product_type` is `"backend_api"` or `"cli_tool"` → scope to developer-facing aesthetics only (terminal colors, ASCII art style, README design). Skip color palette, typography, WCAG checks. Set `"design_system_scope": "minimal"` in carry-forward.

// [mode: turbo]
1. Load carry-forward: `phases.p01_discovery` (domain, target user, product type)
2. Load carry-forward: `phases.p02_architecture` (frontend framework, styling approach)
3. Determine design direction based on:
   - Domain: FinTech → trust, precision. HealthTech → calm, accessible. DevTools → functional, dark mode. Consumer → vibrant, playful.
   - Target user: Enterprise → polished, conservative. Startup → modern, bold. Developer → minimal, keyboard-first.
   - Product type: web_app → responsive web. mobile_app → platform conventions. cli_tool → terminal aesthetics.

---

## STEP 2: EXECUTE

### 2a. Design Identity
- **Design System Name:** (e.g., "NovaPay Design System" or "Pulse UI")
- **Design Philosophy:** 1-2 sentences capturing the visual voice
- **Inspiration References:** 3 real products with similar aesthetic targets (cite actual products: Linear, Stripe, Notion, etc.)

### 2b. Color System
- **Primary Color:** HSL value + hex (chosen for domain appropriateness + accessibility)
- **Secondary Color:** Complementary or analogous
- **Neutral Scale:** 10-step grayscale from background to foreground
- **Semantic Colors:** Success (green), Warning (amber), Error (red), Info (blue)
- **Dark Mode:** Full dark mode palette (not just inverted)
- Provide all colors as CSS custom properties:
  ```css
  :root {
    --color-primary-50: #...;
    --color-primary-500: #...;
    --color-primary-900: #...;
  }
  ```
- **WCAG Check:** Primary on background MUST pass AA contrast ratio (≥4.5:1 for text)

### 2c. Typography
- **Font Family:** Choose from Google Fonts (Inter, Outfit, Plus Jakarta Sans, Space Grotesk, etc.)
- **Type Scale:** Define sizes for: display, h1-h6, body, small, caption
- **Line Heights:** 1.2 for headings, 1.5-1.6 for body
- **Font Weights:** Regular (400), Medium (500), Semibold (600), Bold (700)
- Provide as CSS:
  ```css
  :root {
    --font-family: 'Inter', system-ui, sans-serif;
    --font-size-xs: 0.75rem;
    --font-size-sm: 0.875rem;
    --font-size-base: 1rem;
    --font-size-lg: 1.125rem;
    --font-size-xl: 1.25rem;
    --font-size-2xl: 1.5rem;
    --font-size-3xl: 2rem;
    --font-size-4xl: 2.5rem;
  }
  ```

### 2d. Spacing & Layout
- **Spacing Scale:** 4px base unit (4, 8, 12, 16, 20, 24, 32, 40, 48, 64, 80, 96)
- **Border Radius:** Small (4px), Medium (8px), Large (12px), Full (9999px)
- **Container Max-Width:** 1200px (or 1440px for dashboard-heavy apps)
- **Grid System:** 12-column or flexible CSS Grid
- **Responsive Breakpoints:**
  - Mobile: 0-639px
  - Tablet: 640-1023px
  - Desktop: 1024-1279px
  - Wide: 1280px+

### 2e. Component Library Specification

Define the core component set. For each component:
- Visual description
- States (default, hover, active, disabled, loading, error)
- Sizes (sm, md, lg) if applicable
- Accessibility requirements

**Minimum Component Set:**
1. **Button** — Primary, Secondary, Ghost, Destructive variants
2. **Input** — Text, Email, Password, Textarea, with labels and error states
3. **Card** — Container with optional header, body, footer
4. **Navigation** — Header nav, sidebar nav, mobile hamburger
5. **Modal/Dialog** — Centered overlay with backdrop
6. **Toast/Notification** — Success, error, warning, info
7. **Table** — Data table with sort, pagination
8. **Badge/Tag** — Status indicators
9. **Avatar** — User avatar with fallback initials
10. **Loading** — Spinner, skeleton, progress bar

### 2f. Micro-Animations
- **Transitions:** Define default duration (150ms) and easing (ease-out)
- **Hover effects:** Scale, shadow lift, color shift
- **Page transitions:** Fade-in, slide-in
- **Loading states:** Skeleton pulse, spinner
- **Feedback:** Button press scale-down, success checkmark

### 2g. Accessibility Standards
- WCAG 2.1 AA compliance (minimum)
- Focus visible indicators on all interactive elements
- Keyboard navigation for all flows
- Screen reader labels for icons and images
- Reduced motion support via `prefers-reduced-motion`

---

## STEP 3: REFLECT

- [ ] Colors pass WCAG AA contrast ratio check
- [ ] Typography scale is consistent (no random sizes)
- [ ] Component set covers all core user flows from Phase 01
- [ ] Dark mode is a complete palette, not just background swap
- [ ] Responsive breakpoints match the product type (mobile-first if applicable)
- [ ] Accessibility is not an afterthought

---

## STEP 4: VALIDATE

// turbo
1. Validate against `.agent/templates/03_design_system_schema.json`
2. Save to `.agent/memory/episodic/phase_outputs/03_design_system.json`
3. Update carry-forward: `phases.p03_design`
4. Log decision, update state
5. Display Exit Card

```
╔══════════════════════════════════════════════════════════╗
║  ✅ Phase 03 COMPLETE — Design System & UX Engineering   ║
║  ─────────────────────────────────────────────────────── ║
║  System:       {design_system_name}                     ║
║  Primary:      {primary_color}                          ║
║  Font:         {font_family}                            ║
║  Components:   {component_count} defined                ║
║  Dark Mode:    ✅ Included                               ║
║  A11y:         WCAG 2.1 AA                              ║
║  ─────────────────────────────────────────────────────── ║
║  Next: Phase 04 — Mega-Prompt & Agent Design             ║
╚══════════════════════════════════════════════════════════╝
```

---

*Phase 03 complete → `/nexus continue` to advance to Phase 04*
