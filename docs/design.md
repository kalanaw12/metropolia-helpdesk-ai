# Design notes

Moved from the README. Phase 6 added dark mode, bigger text, high contrast, a bottom navigation bar, onboarding, skeletons and page transitions on top of this.

<a id="design"></a>
## Design: the taste skill, and where the brief won

The visual design follows the `design-taste-frontend` skill in this project:

- **Colours** come from its brand mode, fed with the Student's Guide's own colours (ink `#363E3C`,
  orange `#FF5000`, light grey `#F1F1F1`). Orange buttons carry a near-black label, which passes
  contrast.
- **Type, buttons and layout** were dealt by the skill, not picked by taste: Schibsted Grotesk
  (self-hosted, OFL licence), block buttons, a mega-nav that becomes a full-screen sheet on phones,
  one dark band and a type close.
- **Spacing and motion** use its spacing scale, its timings (150 ms in, 120 ms out, 90 ms press) and
  its hover and press steps, with a 2 px focus ring. Everything rests under reduced motion.
- **Structure** follows the Student services page: breadcrumbs, title and intro on a peach band,
  service blocks, "Looking for these?" cards, and a light grey footer.

The skill's finish gate checks pages against marketing-site rules. Its last run ended
**`GATE: OPEN 41`**, with the three rounds used up. I fixed what fitted: one container on every
section, focus rings that show on every background, contrast on the dark band, overflow at 320 px,
headings as nouns, and a hero with its action. The remaining 41 findings are rules that conflict
with this brief, so I left them on purpose:

- **"One section per screen" and "the hero fills the first screen alone"** (about 30 findings). On a
  phone this would push the two main options below the fold; the brief puts them on the main screen.
- **"No visual" and "no dealt moment"** (5 findings). The skill wants photographs and award-site
  effects; the brief says not to use Metropolia's images, and stock photos would add nothing to a
  helpdesk.
- **Desktop container edges** (6 findings). Desktop is secondary in this brief.
- **Waived, with reasons in `.taste-skill/waivers.json`:** the visible sample-data labels (required
  by the brief, never hidden) and the second option heading.

I also didn't use the skill's Google Fonts link: the strict Content-Security-Policy and students'
privacy both need self-hosted files.


<a id="how-it-works"></a>
