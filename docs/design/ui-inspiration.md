# UI inspiration

The owner supplied `background-paths.reference.tsx` as design inspiration for the
demo UI (roadmap H30-H38). It is a reference, not a component to ship unchanged.

**Stack it implies:** React, TypeScript, Tailwind and shadcn/ui, with shared
components in `components/ui` (where the shadcn CLI writes and where the
reference's `@/components/ui/button` import resolves). Extra packages:
`framer-motion`, `@radix-ui/react-slot`, `class-variance-authority`, `lucide-react`.

**Tested before the start (12 Dec, throwaway app, proposed stack):** Vite 8,
React 19, TypeScript 7, Tailwind 4, framer-motion 15, with the shadcn folder layout
written by hand instead of through the shadcn CLI. The reference component compiled
unchanged, and its headline and button rendered correctly (checked in Chrome, dark mode). Install about 100 s, build 7 s. Next.js needed 13 minutes
just to create the app on this laptop, so Vite is the recommendation.

**Owner's requirements**
- Buttons and navbars have soft edges: rounded corners, no square ones. The
  reference button is the guide (`rounded-2xl` frame, `rounded-[1.15rem]` inside,
  soft shadow). The navbar follows the same shape, as a floating rounded bar.
  Set this once through shadcn's `--radius` and the button variants.

**What to take from it**
- Near-monochrome palette, very large tight headline, one clear action.
- Fine lines flowing across the page. In Graise a line can stand for a role over
  time, so the same motif can become the timeline that shows which dated fact
  covers the question's date.

**Proposed for Graise (not yet agreed)**
- Flowing lines on the opening screen only, where the person + date question is
  asked. Results sit on a plain background: the evidence must be easy to read.
- Replace the placeholder title and the "Discover Excellence" button with the question form.
- No stock photos. The demo names real people, so unrelated photos would mislead.

**Fix when adapting**
- The lines slide off screen partway through each cycle: 72 of 72 were visible at
  2 s, 1 at 14 s and 72 again at 26 s, so the page looks empty for several seconds.
  Keep the peak `pathOffset` well below 1 (try 0.4) so some lines always show.
- `Math.random()` during render gives different server and client output; use a
  duration derived from the path index.
- 72 endlessly animated paths are heavy: use fewer, and stop them under
  `prefers-reduced-motion`.
- The headline is split into one span per letter; give the `h1` an `aria-label`
  and hide the spans from screen readers.
