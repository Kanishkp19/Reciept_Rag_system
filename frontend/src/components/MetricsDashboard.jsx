import { useState, useEffect, useCallback } from 'react'
import styles from './MetricsDashboard.module.css'

const API_BASE = 'http://localhost:8000/api/v1'

const ROUTE_COLORS = {
    DIRECT_LOOKUP: '#22d3ee',
    STRUCTURED_SEARCH: '#a78bfa',
    SEMANTIC_RAG: '#34d399',
}

const ROUTE_ICONS = {
    DIRECT_LOOKUP: '🎯',
    STRUCTURED_SEARCH: '🔢',
    SEMANTIC_RAG: '🧠',
}

function StatCard({ label, value, sub, color }) {
    return (
        <div className={styles.statCard}>
            <div className={styles.statValue} style={{ color }}>
                {value}
            </div>
            <div className={styles.statLabel}>{label}</div>
            {sub && <div className={styles.statSub}>{sub}</div>}
        </div>
    )
}

function RouteBar({ breakdown, total }) {
    if (!breakdown || total === 0) return null
    return (
        <div className={styles.routeSection}>
            <div className={styles.sectionTitle}>Route Breakdown</div>
            <div className={styles.routeBar}>
                {Object.entries(breakdown).map(([route, count]) => {
                    const pct = total > 0 ? (count / total) * 100 : 0
                    return (
                        <div
                            key={route}
                            className={styles.routeSegment}
                            style={{ width: `${pct}%`, background: ROUTE_COLORS[route] || '#6b7280' }}
                            title={`${route}: ${count} queries (${pct.toFixed(1)}%)`}
                        />
                    )
                })}
            </div>
            <div className={styles.routeLegend}>
                {Object.entries(breakdown).map(([route, count]) => (
                    <div key={route} className={styles.legendItem}>
                        <span
                            className={styles.legendDot}
                            style={{ background: ROUTE_COLORS[route] || '#6b7280' }}
                        />
                        <span>{ROUTE_ICONS[route] || '•'} {route.replace('_', ' ')}</span>
                        <span className={styles.legendCount}>{count}</span>
                    </div>
                ))}
            </div>
        </div>
    )
}

function ConfidenceGauge({ value }) {
    const pct = Math.round(value * 100)
    const color = pct >= 70 ? '#34d399' : pct >= 40 ? '#fbbf24' : '#f87171'
    return (
        <div className={styles.gaugeWrap}>
            <svg viewBox="0 0 100 55" className={styles.gaugeSvg}>
                <path d="M10,50 A40,40 0 0,1 90,50" fill="none" stroke="#1e293b" strokeWidth="10" />
                <path
                    d="M10,50 A40,40 0 0,1 90,50"
                    fill="none"
                    stroke={color}
                    strokeWidth="10"
                    strokeDasharray={`${pct * 1.257} 125.7`}
                    strokeLinecap="round"
                />
            </svg>
            <div className={styles.gaugeValue} style={{ color }}>{pct}%</div>
            <div className={styles.gaugeLabel}>Avg Confidence</div>
        </div>
    )
}

export default function MetricsDashboard() {
    const [open, setOpen] = useState(false)
    const [metrics, setMetrics] = useState(null)
    const [loading, setLoading] = useState(false)
    const [lastUpdated, setLastUpdated] = useState(null)

    const fetchMetrics = useCallback(async () => {
        setLoading(true)
        try {
            const res = await fetch(`${API_BASE}/metrics/`)
            if (res.ok) {
                const data = await res.json()
                setMetrics(data.metrics)
                setLastUpdated(new Date())
            }
        } catch {
            // silently fail — backend may not be up
        } finally {
            setLoading(false)
        }
    }, [])

    // Auto-refresh every 10s when open
    useEffect(() => {
        if (!open) return
        fetchMetrics()
        const id = setInterval(fetchMetrics, 10_000)
        return () => clearInterval(id)
    }, [open, fetchMetrics])

    const handleReset = async () => {
        await fetch(`${API_BASE}/metrics/reset`, { method: 'POST' })
        fetchMetrics()
    }

    const m = metrics

    return (
        <div className={styles.wrapper}>
            <button
                className={`${styles.toggleBtn} ${open ? styles.toggleBtnActive : ''}`}
                onClick={() => setOpen(o => !o)}
            >
                <span>📊</span>
                <span>Live Stats</span>
                {m && m.total_queries > 0 && (
                    <span className={styles.queryBadge}>{m.total_queries}</span>
                )}
                <span className={styles.chevron}>{open ? '▲' : '▼'}</span>
            </button>

            {open && (
                <div className={styles.panel}>
                    <div className={styles.panelHeader}>
                        <span className={styles.panelTitle}>Evaluation Metrics</span>
                        <div className={styles.panelActions}>
                            {lastUpdated && (
                                <span className={styles.lastUpdated}>
                                    Updated {lastUpdated.toLocaleTimeString()}
                                </span>
                            )}
                            <button className={styles.refreshBtn} onClick={fetchMetrics} disabled={loading}>
                                {loading ? '⟳' : '↻'} Refresh
                            </button>
                            <button className={styles.resetBtn} onClick={handleReset}>
                                Reset
                            </button>
                        </div>
                    </div>

                    {!m || m.total_queries === 0 ? (
                        <div className={styles.empty}>
                            No queries yet. Run a search to see live metrics.
                        </div>
                    ) : (
                        <>
                            <div className={styles.statsGrid}>
                                <StatCard
                                    label="Total Queries"
                                    value={m.total_queries}
                                    color="#e2e8f0"
                                />
                                <StatCard
                                    label="Avg Latency"
                                    value={`${m.avg_latency_ms.toFixed(0)}ms`}
                                    sub={`Recent: ${m.recent_avg_latency_ms.toFixed(0)}ms`}
                                    color="#fbbf24"
                                />
                                <StatCard
                                    label="Cache Hit Rate"
                                    value={`${(m.cache_hit_rate * 100).toFixed(1)}%`}
                                    sub={`${m.cache_hits} hits`}
                                    color="#22d3ee"
                                />
                                <StatCard
                                    label="DSA Bypass Rate"
                                    value={`${(m.structured_bypass_rate * 100).toFixed(1)}%`}
                                    sub="Queries skipping LLM"
                                    color="#a78bfa"
                                />
                                <StatCard
                                    label="Precision@k"
                                    value={`${(m.precision_proxy_at_k * 100).toFixed(1)}%`}
                                    sub="Confidence ≥ 70%"
                                    color="#34d399"
                                />
                                <StatCard
                                    label="Hallucination Risk"
                                    value={`${(m.hallucination_risk_rate * 100).toFixed(1)}%`}
                                    sub="Low confidence rate"
                                    color={m.hallucination_risk_rate > 0.3 ? '#f87171' : '#34d399'}
                                />
                            </div>

                            <div className={styles.bottomRow}>
                                <RouteBar breakdown={m.route_breakdown} total={m.total_queries} />
                                <ConfidenceGauge value={m.avg_confidence} />
                            </div>
                        </>
                    )}
                </div>
            )}
        </div>
    )
}
