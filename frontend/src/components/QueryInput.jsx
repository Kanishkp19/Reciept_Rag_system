import React, { useRef, useEffect } from 'react'
import styles from './QueryInput.module.css'

export default function QueryInput({
  query, setQuery, topK, setTopK,
  retrieveOnly, setRetrieveOnly,
  onSubmit, loading
}) {
  const inputRef = useRef(null)

  useEffect(() => {
    inputRef.current?.focus()
  }, [])

  const handleKey = (e) => {
    if (e.key === 'Enter' && !loading) onSubmit(query)
  }

  const examples = [
    "What items cost more than 50,000 KRW?",
    "Show me receipts from last month",
    "Which store has the highest total?",
  ]

  return (
    <div className={styles.wrapper}>
      <div className={`${styles.searchBox} ${loading ? styles.loading : ''}`}>
        <div className={styles.searchIcon}>
          {loading
            ? <div className={styles.spinner} />
            : <svg width="18" height="18" viewBox="0 0 18 18" fill="none">
                <circle cx="7.5" cy="7.5" r="5.5" stroke="currentColor" strokeWidth="1.5"/>
                <path d="M12 12l3.5 3.5" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round"/>
              </svg>
          }
        </div>
        <input
          ref={inputRef}
          className={styles.input}
          type="text"
          value={query}
          onChange={e => setQuery(e.target.value)}
          onKeyDown={handleKey}
          placeholder="Ask a question about your receipts…"
          disabled={loading}
          spellCheck={false}
          autoComplete="off"
        />
        <button
          className={styles.submitBtn}
          onClick={() => onSubmit(query)}
          disabled={loading || !query.trim()}
        >
          {loading ? 'Searching…' : 'Search'}
        </button>
      </div>

      {/* Controls */}
      <div className={styles.controls}>
        <div className={styles.controlGroup}>
          <label className={styles.label}>Top-K results</label>
          <div className={styles.segmented}>
            {[3, 5, 10].map(k => (
              <button
                key={k}
                className={`${styles.segBtn} ${topK === k ? styles.segActive : ''}`}
                onClick={() => setTopK(k)}
                disabled={loading}
              >
                {k}
              </button>
            ))}
          </div>
        </div>

        <div className={styles.divider} />

        <div className={styles.controlGroup}>
          <label className={styles.label}>Mode</label>
          <div className={styles.segmented}>
            <button
              className={`${styles.segBtn} ${!retrieveOnly ? styles.segActive : ''}`}
              onClick={() => setRetrieveOnly(false)}
              disabled={loading}
            >
              ✦ Explain with AI
            </button>
            <button
              className={`${styles.segBtn} ${retrieveOnly ? styles.segActive : ''}`}
              onClick={() => setRetrieveOnly(true)}
              disabled={loading}
            >
              ⚡ Fast Retrieve
            </button>
          </div>
        </div>
      </div>

      {/* Example queries */}
      <div className={styles.examples}>
        <span className={styles.examplesLabel}>Try:</span>
        {examples.map((ex, i) => (
          <button
            key={i}
            className={styles.exampleChip}
            onClick={() => { setQuery(ex); onSubmit(ex) }}
            disabled={loading}
          >
            {ex}
          </button>
        ))}
      </div>
    </div>
  )
}
