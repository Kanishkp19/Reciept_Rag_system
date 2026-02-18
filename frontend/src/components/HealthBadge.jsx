import React from 'react'
import styles from './HealthBadge.module.css'

export default function HealthBadge({ health }) {
  if (!health) return null

  const isHealthy = health.status === 'healthy'
  const isUnreachable = health.status === 'unreachable'
  const llmOk = health.generator?.status === 'healthy'

  return (
    <div className={styles.wrapper}>
      <div className={`${styles.badge} ${isUnreachable ? styles.error : isHealthy ? styles.ok : styles.warn}`}>
        <span className={styles.dot} />
        {isUnreachable ? 'Offline' : isHealthy ? 'API Online' : 'Degraded'}
      </div>
      {!isUnreachable && (
        <div className={`${styles.badge} ${llmOk ? styles.ok : styles.error}`}>
          <span className={styles.dot} />
          LLM {llmOk ? 'Online' : 'Offline'}
        </div>
      )}
      {health.retriever?.index_size && (
        <div className={styles.info}>
          {health.retriever.index_size.toLocaleString()} docs
        </div>
      )}
    </div>
  )
}
