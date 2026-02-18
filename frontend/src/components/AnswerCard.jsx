import React from 'react'
import styles from './AnswerCard.module.css'

const BADGE_CONFIG = {
  used_dsa: { label: 'DSA', color: 'dsa', title: 'Deterministic — fast & exact' },
  used_vector_search: { label: 'Vector Search', color: 'vector', title: 'Semantic similarity search' },
  used_llm: { label: 'LLM', color: 'llm', title: 'Probabilistic AI generation' },
}

function ConfidenceBar({ value }) {
  const pct = Math.round(value * 100)
  const color = value >= 0.8 ? 'high' : 'medium'
  const label = value >= 0.8 ? '🟢 High confidence' : '🟡 Medium confidence'
  const bars = Math.round(value * 10)

  return (
    <div className={styles.confidence}>
      <div className={styles.confidenceHeader}>
        <span className={styles.confidenceLabel}>Confidence</span>
        <span className={`${styles.confidencePct} ${styles[color]}`}>{pct}%</span>
      </div>
      <div className={styles.barTrack}>
        <div
          className={`${styles.barFill} ${styles[color]}`}
          style={{ width: `${pct}%` }}
        />
      </div>
      <div className={styles.confidenceLevel}>{label}</div>
    </div>
  )
}

export default function AnswerCard({ answer, confidence, processing }) {
  const badges = Object.entries(BADGE_CONFIG)
    .filter(([key]) => processing?.[key])
    .map(([, cfg]) => cfg)

  return (
    <div className={styles.card}>
      {/* Top row */}
      <div className={styles.header}>
        <div className={styles.titleRow}>
          <span className={styles.checkmark}>✓</span>
          <h2 className={styles.title}>Answer</h2>
        </div>
        <ConfidenceBar value={confidence} />
      </div>

      {/* Answer text */}
      <p className={styles.answerText}>{answer}</p>

      {/* Processing badges */}
      {badges.length > 0 && (
        <div className={styles.badges}>
          {badges.map((b, i) => (
            <span
              key={i}
              className={`${styles.badge} ${styles[`badge_${b.color}`]}`}
              title={b.title}
            >
              {b.label}
            </span>
          ))}
        </div>
      )}
    </div>
  )
}
