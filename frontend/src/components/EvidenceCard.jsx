import React, { useState } from 'react'
import styles from './EvidenceCard.module.css'

// Simple markdown renderer (no external deps needed for this subset)
function renderMarkdown(text) {
  if (!text) return null
  const lines = text.split('\n')
  return lines.map((line, i) => {
    // Bold
    let content = line.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
    // Bullet
    const isBullet = content.trim().startsWith('•') || content.trim().startsWith('-')
    if (isBullet) {
      content = content.replace(/^[\s•\-]+/, '')
      return (
        <li
          key={i}
          className={styles.bulletItem}
          dangerouslySetInnerHTML={{ __html: content }}
        />
      )
    }
    if (!content.trim()) return <div key={i} className={styles.spacer} />
    return (
      <p
        key={i}
        className={styles.paragraph}
        dangerouslySetInnerHTML={{ __html: content }}
      />
    )
  })
}

export default function EvidenceCard({ evidence }) {
  const [open, setOpen] = useState(true)

  return (
    <div className={styles.card}>
      <button className={styles.header} onClick={() => setOpen(o => !o)}>
        <div className={styles.titleRow}>
          <span className={styles.icon}>
            <svg width="14" height="14" viewBox="0 0 14 14" fill="none">
              <circle cx="7" cy="7" r="5.5" stroke="currentColor" strokeWidth="1.3"/>
              <path d="M5 6.5l1.5 1.5L9.5 4.5" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" strokeLinejoin="round"/>
            </svg>
          </span>
          <span className={styles.title}>Evidence & Verification</span>
        </div>
        <div className={`${styles.chevron} ${open ? styles.open : ''}`}>
          <svg width="12" height="12" viewBox="0 0 12 12" fill="none">
            <path d="M3 4.5l3 3 3-3" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"/>
          </svg>
        </div>
      </button>

      {open && (
        <div className={styles.body}>
          <div className={styles.truthPill}>
            <span className={styles.truthDot} />
            Truth-verified chain
          </div>
          <ul className={styles.list}>
            {renderMarkdown(evidence)}
          </ul>
        </div>
      )}
    </div>
  )
}
