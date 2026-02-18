import React from 'react'
import styles from './SkeletonLoader.module.css'

export default function SkeletonLoader() {
  return (
    <div className={styles.wrapper}>
      <div className={styles.grid}>
        {/* Answer skeleton */}
        <div className={styles.card}>
          <div className={styles.cardHeader}>
            <div className={styles.row}>
              <div className={`skeleton ${styles.circle}`} />
              <div className={`skeleton ${styles.titleBar}`} />
            </div>
            <div className={`skeleton ${styles.confBar}`} />
          </div>
          <div className={styles.lines}>
            <div className={`skeleton ${styles.line}`} />
            <div className={`skeleton ${styles.line} ${styles.line80}`} />
            <div className={`skeleton ${styles.line} ${styles.line90}`} />
            <div className={`skeleton ${styles.line} ${styles.line60}`} />
          </div>
          <div className={styles.badgeRow}>
            <div className={`skeleton ${styles.badge}`} />
            <div className={`skeleton ${styles.badge}`} />
          </div>
        </div>

        {/* Evidence skeleton */}
        <div className={styles.card}>
          <div className={styles.cardHeader}>
            <div className={`skeleton ${styles.titleBar}`} />
          </div>
          <div className={styles.lines}>
            {[1, 2, 3].map(i => (
              <div key={i} className={`skeleton ${styles.evidenceLine}`} />
            ))}
          </div>
        </div>
      </div>

      {/* Results skeleton */}
      <div className={styles.resultsList}>
        {[1, 2, 3].map(i => (
          <div key={i} className={`skeleton ${styles.resultItem}`} />
        ))}
      </div>
    </div>
  )
}
