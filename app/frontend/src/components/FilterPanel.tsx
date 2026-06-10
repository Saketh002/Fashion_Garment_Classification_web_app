import { useState, useEffect } from 'react'
import { FilterOptions, ActiveFilters } from '../api/client'

const CHIP_SECTIONS: { label: string; optionKey: keyof FilterOptions; filterKey: keyof ActiveFilters }[] = [
  { label: 'Garment Type',     optionKey: 'garment_type',       filterKey: 'garment_type' },
  { label: 'Style',            optionKey: 'style',              filterKey: 'style' },
  { label: 'Material',         optionKey: 'material',           filterKey: 'material' },
  { label: 'Color',            optionKey: 'color',              filterKey: 'color' },
  { label: 'Pattern',          optionKey: 'pattern',            filterKey: 'pattern' },
  { label: 'Season',           optionKey: 'season',             filterKey: 'season' },
  { label: 'Occasion',         optionKey: 'occasion',           filterKey: 'occasion' },
  { label: 'Consumer Profile', optionKey: 'consumer_profile',   filterKey: 'consumer_profile' },
  { label: 'Continent',        optionKey: 'location_continent', filterKey: 'continent' },
  { label: 'Country',          optionKey: 'location_country',   filterKey: 'country' },
  { label: 'City',             optionKey: 'location_city',      filterKey: 'city' },
]

// Best-effort CSS colour map for swatch dots next to colour chips
const CSS_COLOR_MAP: Record<string, string> = {
  black: '#111', white: '#f5f5f5', red: '#e53e3e', blue: '#3182ce',
  green: '#38a169', yellow: '#ecc94b', orange: '#dd6b20', pink: '#d53f8c',
  purple: '#805ad5', brown: '#744210', gray: '#718096', grey: '#718096',
  gold: '#d4af37', silver: '#a0aec0', cream: '#fffdd0', beige: '#f5f0dc',
  navy: '#1a365d', maroon: '#742a2a', olive: '#556b2f', coral: '#ff7f50',
  teal: '#2c7a7b', turquoise: '#38b2ac', violet: '#9f7aea', indigo: '#4c51bf',
  magenta: '#d53f8c', cyan: '#00bcd4', lime: '#84cc16', ivory: '#fffff0',
  nude: '#e8c5a0', 'off-white': '#fafafa', 'light blue': '#90cdf4',
  'dark brown': '#4a2c0a', 'light grey': '#e2e8f0', 'light gray': '#e2e8f0',
  mustard: '#c4ac00', 'pastel yellow': '#fff4a3', 'neon yellow': '#cfff04',
  'sage green': '#b2c8a0', 'rust orange': '#c84b31', 'light yellow': '#fef9c3',
  'mustard yellow': '#c4ac00',
}

function colorSwatch(val: string): string {
  const lower = val.toLowerCase()
  if (CSS_COLOR_MAP[lower]) return CSS_COLOR_MAP[lower]
  const last = lower.split(/[\s-]/).pop() ?? ''
  return CSS_COLOR_MAP[last] ?? lower
}

interface Props {
  options: FilterOptions
  active: ActiveFilters
  onChange: (key: string, value: string | undefined) => void
}

// Debounced text input for free-text filters (trend notes)
function DebouncedInput({
  value, placeholder, onChange,
}: { value: string; placeholder: string; onChange: (v: string | undefined) => void }) {
  const [local, setLocal] = useState(value)

  // Keep in sync if parent clears the filter
  useEffect(() => { setLocal(value) }, [value])

  useEffect(() => {
    const t = setTimeout(() => onChange(local || undefined), 350)
    return () => clearTimeout(t)
  }, [local, onChange])

  return (
    <input
      type="text"
      value={local}
      onChange={e => setLocal(e.target.value)}
      placeholder={placeholder}
      className="w-full text-xs px-2.5 py-1.5 border border-gray-200 rounded-lg bg-gray-50 focus:outline-none focus:ring-1 focus:ring-indigo-300 focus:bg-white"
    />
  )
}

export default function FilterPanel({ options, active, onChange }: Props) {
  const activeCount = Object.values(active).filter(v => v && v !== active.q).length

  const clearAll = () => {
    CHIP_SECTIONS.forEach(s => onChange(s.filterKey, undefined))
    onChange('trend_notes', undefined)
  }

  return (
    <div className="flex-1 overflow-y-auto px-4 pb-6">
      {activeCount > 0 && (
        <button
          onClick={clearAll}
          className="w-full text-xs text-indigo-600 hover:underline text-left mb-3"
        >
          Clear all filters
        </button>
      )}

      {/* ── Chip-based filters ─────────────────────────────────── */}
      {CHIP_SECTIONS.map(({ label, optionKey, filterKey }) => {
        const values = options[optionKey]
        if (!values || values.length === 0) return null
        const current = active[filterKey]
        const isColor = optionKey === 'color'

        return (
          <div key={filterKey} className="mb-5">
            <h3 className="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-2">
              {label}
            </h3>
            <div className="flex flex-wrap gap-1.5">
              {values.map(val => (
                <button
                  key={val}
                  onClick={() => onChange(filterKey, current === val ? undefined : val)}
                  className={`text-xs px-2.5 py-1 rounded-full border transition-colors capitalize flex items-center gap-1.5 ${
                    current === val
                      ? 'bg-indigo-600 text-white border-indigo-600'
                      : 'bg-white text-gray-600 border-gray-200 hover:border-indigo-300'
                  }`}
                >
                  {isColor && (
                    <span
                      className="inline-block w-2.5 h-2.5 rounded-full border border-black/10 shrink-0"
                      style={{ background: colorSwatch(val) }}
                    />
                  )}
                  {val}
                </button>
              ))}
            </div>
          </div>
        )
      })}

      {/* ── Trend Notes — free-text filter ─────────────────────── */}
      <div className="mb-5">
        <h3 className="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-2">
          Trend Notes
        </h3>
        <DebouncedInput
          value={active.trend_notes ?? ''}
          placeholder="e.g. bohemian, sustainable…"
          onChange={v => onChange('trend_notes', v)}
        />
        {active.trend_notes && (
          <button
            onClick={() => onChange('trend_notes', undefined)}
            className="mt-1 text-xs text-indigo-500 hover:underline"
          >
            Clear
          </button>
        )}
      </div>
    </div>
  )
}
