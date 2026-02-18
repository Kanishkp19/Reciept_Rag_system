# Receipt RAG UI

A precision-grade frontend for the Receipt RAG backend. Built with React + Vite.

## Design Philosophy

**"A search engine with a built-in auditor"** — fast for facts, careful with explanations, transparent about confidence.

- Dark, data-forward aesthetic with an industrial-refined feel
- Truth-first: evidence always shown alongside answers
- Confidence gating enforced (0.65 floor)
- Processing badges show exactly how the system reasoned

## Setup

### Prerequisites
- Node.js 18+
- Backend running at `http://localhost:8000`

### Install & Run

```bash
npm install
npm run dev
```

Visit: [http://localhost:5173](http://localhost:5173)

### Build for Production

```bash
npm run build
npm run preview
```

## API Proxy

The Vite dev server proxies `/api` → `http://localhost:8000` (see `vite.config.js`).

For production, configure your web server (nginx/caddy) to proxy the same path.

## UI Sections

### 1. Query Input
- Full-text search bar with Enter-to-submit
- Top-K selector (3/5/10)
- Mode toggle: **Explain with AI** vs **Fast Retrieve**
- Example queries for quick testing

### 2. Answer Card (appears when confidence ≥ 0.65)
- Answer text with left-border accent
- Confidence bar (green ≥ 80%, yellow 65–80%)
- Processing badges: DSA (blue), Vector Search (purple), LLM (orange)

### 3. Results List
- Click any result card to expand with full metadata
- Sorted by relevance/rank from the API

### 4. Evidence Card (sticky sidebar)
- Collapsible markdown-rendered evidence chain
- Always visible alongside the answer
- Truth-verified indicator

### 5. Health Badge (header)
- Live `/api/v1/health/` polling on load
- Shows API and LLM status

## Demo Mode

When the backend is unreachable, the app falls back to mock data so you can develop the UI independently.

## File Structure

```
src/
  App.jsx                   # Root layout, state, API calls
  App.module.css            # Layout styles
  index.css                 # Global CSS variables & animations
  components/
    QueryInput.jsx          # Search bar + controls
    AnswerCard.jsx          # Answer + confidence + badges
    ResultsList.jsx         # Expandable result cards
    EvidenceCard.jsx        # Collapsible evidence panel
    HealthBadge.jsx         # API health indicator
    SkeletonLoader.jsx      # Loading state skeleton
```
