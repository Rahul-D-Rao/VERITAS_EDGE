# Design System — Veritas Edge

## Creative Direction
**Archival Research Instrument + Editorial Monograph.** Designed to feel like a serious, independent research laboratory workstation rather than a generic SaaS template or AI chatbot wrapper.

## Prohibitions Enforced
- Zero purple/blue AI gradients or neon glows.
- Zero glassmorphism or floating blurred orbs.
- Zero rounded card-soup dashboards; hierarchy relies on typography, hairline rules, spacing, and tabular alignment.
- Zero fake typing animations, placeholder charts, or unimplemented buttons.

## Color System (WCAG 2.2 AA Contrast)
| Token | Hex | Usage |
|---|---|---|
| `--bg-canvas` | `#F5F2EB` | Warm archival paper background |
| `--bg-surface` | `#FFFFFF` | Crisp cotton reading/data sheets |
| `--bg-rail` | `#EBE6DC` | Muted linen navigation rail |
| `--ink-primary` | `#16191D` | Primary carbon ink text |
| `--ink-secondary` | `#434A54` | Body and table secondary copy |
| `--rule` | `#DDD7CA` | Editorial hairline borders |
| `--accent` | `#B3412B` | Vermilion accent for citations & active marks |
| `--verified` | `#1B6649` | Forest green for grounded & verified evidence |
| `--partial` | `#9E6312` | Ochre amber for partial/caveat indicators |
| `--abstain` | `#8F282A` | Crimson ink for abstention & errors |

## Typography
- **Display / Editorial Serif:** `Iowan Old Style, Palatino Linotype, Book Antiqua, Georgia, serif`
- **Interface Sans:** `IBM Plex Sans, Segoe UI, system-ui, sans-serif`
- **Technical / Metrics / Citations Mono:** `IBM Plex Mono, ui-monospace, Menlo, monospace` with `tabular-nums`

## Motion & Accessibility
- Purposeful transitions via `framer-motion` (140–180ms settle curves between views and message reveals).
- Full `@media (prefers-reduced-motion: reduce)` respect.
- Semantic HTML landmarks, ARIA labels, keyboard-navigable controls, and visible `:focus-visible` vermilion outlines.
