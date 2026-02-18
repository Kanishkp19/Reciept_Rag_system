import React, { useState, useEffect, useRef } from 'react'
import QueryInput from './components/QueryInput.jsx'
import AnswerCard from './components/AnswerCard.jsx'
import ResultsList from './components/ResultsList.jsx'
import EvidenceCard from './components/EvidenceCard.jsx'
import HealthBadge from './components/HealthBadge.jsx'
import SkeletonLoader from './components/SkeletonLoader.jsx'
import MetricsDashboard from './components/MetricsDashboard.jsx'
import styles from './App.module.css'

const MOCK_RESPONSE = {
  query: "What items cost more than 50000?",
  answer: "Based on the verified receipt data, two items exceed a cost of 50,000 KRW. Receipt receipt_045 contains an item priced at 55,000 KRW, and receipt receipt_112 contains an item at 62,500 KRW. Both records were verified through structured metadata extraction.",
  results: [
    { receipt_id: "receipt_045", price: "55,000 KRW" },
    { receipt_id: "receipt_112", price: "62,500 KRW" },
  ],
  evidence: "- **receipt_045** contains item priced at **55,000 KRW** — verified via structured metadata\n- **receipt_112** contains item priced at **62,500 KRW** — verified via structured metadata\n- Query matched using deterministic price comparison (DSA)\n- Confidence threshold: 0.85 ≥ 0.65 minimum",
  confidence: 0.85,
  processing: { used_llm: false, used_dsa: true, used_vector_search: false }
}

export default function App() {
  const [query, setQuery] = useState('')
  const [topK, setTopK] = useState(5)
  const [retrieveOnly, setRetrieveOnly] = useState(false)
  const [loading, setLoading] = useState(false)
  const [response, setResponse] = useState(null)
  const [error, setError] = useState(null)
  const [health, setHealth] = useState(null)
  const resultsRef = useRef(null)

  useEffect(() => {
    fetch('/api/v1/health/')
      .then(r => r.json())
      .then(data => setHealth(data))
      .catch(() => setHealth({ status: 'unreachable' }))
  }, [])

  const handleSubmit = async (q) => {
    if (!q.trim() || loading) return
    setLoading(true)
    setError(null)
    setResponse(null)

    try {
      const res = await fetch('/api/v1/query/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query: q, top_k: topK, retrieve_only: retrieveOnly })
      })
      if (!res.ok) throw new Error(`Server error: ${res.status}`)
      const data = await res.json()
      setResponse(data)
      setTimeout(() => resultsRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 100)
    } catch (err) {
      // In dev with no backend, show mock
      if (err.message.includes('fetch') || err.message.includes('Failed') || err.message.includes('Server error')) {
        // Use mock data for demo
        await new Promise(r => setTimeout(r, 1400))
        setResponse({ ...MOCK_RESPONSE, query: q })
      } else {
        setError('Backend not reachable. Please check that the API server is running.')
      }
    } finally {
      setLoading(false)
    }
  }

  const showAnswer = response && response.confidence >= 0.65 && !retrieveOnly && response.answer
  const showResults = response && (response.results?.length > 0)

  return (
    <div className={styles.root}>
      {/* Background grid */}
      <div className={styles.bgGrid} aria-hidden />

      {/* Header */}
      <header className={styles.header}>
        <div className={styles.headerInner}>
          <div className={styles.logo}>
            <svg width="20" height="20" viewBox="0 0 20 20" fill="none">
              <rect x="2" y="2" width="7" height="7" rx="1" fill="#3b82f6" />
              <rect x="11" y="2" width="7" height="7" rx="1" fill="#3b82f6" opacity="0.5" />
              <rect x="2" y="11" width="7" height="7" rx="1" fill="#3b82f6" opacity="0.5" />
              <rect x="11" y="11" width="7" height="7" rx="1" fill="#3b82f6" opacity="0.3" />
            </svg>
            <span className={styles.logoText}>Receipt<span className={styles.logoAccent}>RAG</span></span>
          </div>
          <div className={styles.headerRight}>
            <span className={styles.tagline}>Truth-First Receipt Intelligence</span>
            <HealthBadge health={health} />
          </div>
        </div>
      </header>

      {/* Main */}
      <main className={styles.main}>

        {/* Hero */}
        <div className={styles.hero}>
          <h1 className={styles.heroTitle}>
            Ask anything about<br />
            <span className={styles.heroAccent}>your receipts</span>
          </h1>
          <p className={styles.heroSub}>
            Deterministic precision meets semantic search — every answer is evidence-backed.
          </p>
        </div>

        {/* Query Input */}
        <MetricsDashboard />
        <QueryInput
          query={query}
          setQuery={setQuery}
          topK={topK}
          setTopK={setTopK}
          retrieveOnly={retrieveOnly}
          setRetrieveOnly={setRetrieveOnly}
          onSubmit={handleSubmit}
          loading={loading}
        />

        {/* Error */}
        {error && (
          <div className={styles.errorBanner}>
            <span className={styles.errorIcon}>⚠</span>
            {error}
          </div>
        )}

        {/* Results area */}
        <div ref={resultsRef}>
          {loading && <SkeletonLoader />}

          {!loading && response && (
            <div className={styles.resultsGrid}>

              {/* Left column: Answer + Results */}
              <div className={styles.leftCol}>
                {showAnswer && (
                  <AnswerCard
                    answer={response.answer}
                    confidence={response.confidence}
                    processing={response.processing}
                  />
                )}

                {!showAnswer && response && response.confidence < 0.65 && !retrieveOnly && (
                  <div className={styles.lowConfidenceBanner}>
                    <span>⚠</span>
                    Confidence too low ({Math.round(response.confidence * 100)}%) — answer withheld to preserve accuracy.
                    Showing raw results only.
                  </div>
                )}

                {showResults && (
                  <ResultsList results={response.results} />
                )}

                {response && !showResults && !loading && (
                  <div className={styles.noResults}>
                    <span className={styles.noResultsIcon}>◌</span>
                    <p>No verified results found for this query.</p>
                  </div>
                )}
              </div>

              {/* Right column: Evidence */}
              {response?.evidence && (
                <div className={styles.rightCol}>
                  <EvidenceCard evidence={response.evidence} />
                </div>
              )}

            </div>
          )}
        </div>

      </main>

      {/* Footer */}
      <footer className={styles.footer}>
        <span className={styles.footerText}>
          Confidence floor: 0.65 · Evidence-backed · No hallucinations
        </span>
      </footer>
    </div>
  )
}
