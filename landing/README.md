# Landing Page – Resume + Job Match Analyzer

Static landing page built with plain HTML, CSS, and vanilla JavaScript. No build step, no dependencies.

## Quick Start

```bash
# From repo root
cd landing
# Open index.html directly in browser (double-click) OR serve locally:
npx serve .          # or: python -m http.server 8080
```

Then open `http://localhost:8080` (or the file:// URL).

## Configure the App Link

Edit `script.js` and set your deployed Streamlit URL:

```js
const APP_URL = "https://rajukavi2005-resume-checker-app-9n8o20.streamlit.app/";
```

- **Empty (`""`)**: All CTA buttons are disabled and say "App URL not configured".
- **Set**: Buttons become active, read "Check my resume", and open the URL in a new tab.

## Deploy

### GitHub Pages
1. Push the `landing/` folder to a branch (e.g., `gh-pages`) or to `main` under a `/landing` prefix.
2. In GitHub repo settings → Pages → Source: "Deploy from a branch", select the branch/folder.
3. Your page will be at `https://<user>.github.io/<repo>/` (or `/landing/`).

### Netlify (drag & drop)
1. Go to https://app.netlify.com/drop
2. Drag the `landing/` folder onto the page.
3. Netlify gives you a live `*.netlify.app` URL instantly.

### Netlify (Git-linked)
1. Connect your GitHub repo.
2. Build command: *leave empty*
3. Publish directory: `landing`
4. Deploy.

### Vercel
```bash
npx vercel landing
```
Or import the repo in Vercel dashboard, set Output Directory to `landing`.

## File Structure

```
landing/
├── index.html      # Semantic HTML, all copy, accessibility attributes
├── styles.css      # CSS variables, responsive layout, demo sheet styling
├── script.js       # Demo logic (job toggle, highlighter, score counter, ARIA)
└── README.md       # This file
```

## Design System (CSS Variables)

| Token | Value | Use |
|-------|-------|-----|
| `--paper` | `#F7F8FA` | Page background |
| `--sheet` | `#FFFFFF` | Resume sheet, cards |
| `--ink` | `#172033` | Primary text |
| `--muted` | `#525C6F` | Secondary text |
| `--pen-blue` | `#2340C8` | Primary actions, links |
| `--highlighter` | `#FFE45C` | Matched skill highlight |
| `--red-pen` | `#B81F32` | Missing skills, warnings |

Fonts: **Bricolage Grotesque** (headings) + **Source Sans 3** (body) via Google Fonts, with system-ui fallbacks.

## Accessibility Checklist

- [x] Semantic HTML5 (`header`, `main`, `section`, `footer`, `nav`, `ol`, `dl`, `details`)
- [x] Single `<h1>`, logical heading order (`h2` → `h3`)
- [x] Keyboard operable (focus rings, `Enter`/`Space` on toggles)
- [x] `aria-pressed` on job toggle buttons
- [x] `aria-live="polite"` on score and missing-skills region
- [x] WCAG AA contrast ratios
- [x] No horizontal scroll at 320px
- [x] No layout shift when toggling jobs
- [x] `prefers-reduced-motion` respected (instant final state)
- [x] Content visible with JS disabled

## Demo Data (calculated in JS, not hardcoded)

| Job | Required Skills | Matched | Missing | Score |
|-----|-----------------|---------|---------|-------|
| Python intern | Python, SQL, Git, REST APIs | 2 | SQL, REST APIs | 50 |
| Front-end intern | HTML, CSS, JavaScript, React, Git | 4 | React | 80 |

## Browser Support

Modern browsers (last 2 versions): Chrome, Firefox, Safari, Edge. No polyfills needed.

## License

MIT – adapt freely for your own project.
