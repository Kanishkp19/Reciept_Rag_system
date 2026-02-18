import React, { useState } from 'react'
import styles from './ResultsList.module.css'

function ResultCard({ result, rank, index }) {
  const [expanded, setExpanded] = useState(false)

  return (
    <div
      className={`${styles.card} fade-up`}
      style={{ animationDelay: `${index * 0.05}s`, opacity: 0 }}
    >
      <button
        className={styles.cardInner}
        onClick={() => setExpanded(!expanded)}
        aria-expanded={expanded}
      >
        <div className={styles.rank}>#{rank ?? index + 1}</div>
        <div className={styles.info}>
          <div className={styles.receiptId}>
            <svg width="12" height="12" viewBox="0 0 12 12" fill="none" className={styles.receiptIcon}>
              <rect x="1" y="1" width="10" height="10" rx="1.5" stroke="currentColor" strokeWidth="1.2"/>
              <path d="M3 4h6M3 6h6M3 8h4" stroke="currentColor" strokeWidth="1" strokeLinecap="round"/>
            </svg>
            {result.receipt_id}
          </div>
          {result.score !== undefined && (
            <div className={styles.score}>
              Score: {(result.score * 100).toFixed(0)}%
            </div>
          )}
        </div>
        <div className={styles.price}>{result.price}</div>
        <div className={`${styles.chevron} ${expanded ? styles.chevronOpen : ''}`}>
          <svg width="12" height="12" viewBox="0 0 12 12" fill="none">
            <path d="M3 4.5l3 3 3-3" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"/>
          </svg>
        </div>
      </button>

      {expanded && (
        <div className={styles.expanded}>
          <div className={styles.expandedRow}>
            <span className={styles.expandedLabel}>Receipt ID</span>
            <span className={styles.expandedMono}>{result.receipt_id}</span>
          </div>
          <div className={styles.expandedRow}>
            <span className={styles.expandedLabel}>Price</span>
            <span className={styles.expandedMono}>{result.price}</span>
          </div>
          {result.split && (
            <div className={styles.expandedRow}>
              <span className={styles.expandedLabel}>Dataset split</span>
              <span className={styles.expandedMono}>{result.split}</span>
            </div>
          )}
          {result.text && (
            <div className={styles.expandedText}>
              <span className={styles.expandedLabel}>OCR Text</span>
              <pre className={styles.ocrText}>{result.text.slice(0, 200)}{result.text.length > 200 ? '…' : ''}</pre>
            </div>
          )}
        </div>
      )}
    </div>
  )
}

export default function ResultsList({ results }) {
  return (
    <div className={styles.wrapper}>
      <div className={styles.header}>
        <h3 className={styles.title}>Verified Results</h3>
        <span className={styles.count}>{results.length} record{results.length !== 1 ? 's' : ''}</span>
      </div>
      <div className={styles.list}>
        {results.map((r, i) => (
          <ResultCard key={r.receipt_id || i} result={r} rank={r.rank} index={i} />
        ))}
      </div>
    </div>
  )
}
