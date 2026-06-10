import { FilterOptions, ActiveFilters } from '../api/client'

const SECTIONS: { label: string; optionKey: keyof FilterOptions; filterKey: keyof ActiveFilters }[] = [
  { label: 'Garment Type', optionKey: 'garment_type',       filterKey: 'garment_type' },
  { label: 'Style',        optionKey: 'style',              filterKey: 'style' },
  { label: 'Material',     optionKey: 'material',           filterKey: 'material' },
  { label: 'Pattern',      optionKey: 'pattern',            filterKey: 'pattern' },
  { label: 'Season',       optionKey: 'season',             filterKey: 'season' },
  { label: 'Occasion',     optionKey: 'occasion',           filterKey: 'occasion' },
  { label: 'Continent',    optionKey: 'location_continent', filterKey: 'continent' },
  { label: 'Country',      optionKey: 'location_country',   filterKey: 'country' },
  { label: 'City',         optionKey: 'location_city',      filterKey: 'city' },
]

interface Props {
  options: FilterOptions
  active: ActiveFilters
  onChange: (key: string, value: string | undefined) => void
}

export default function FilterPanel({ options, active, onChange }: Props) {
  const activeCount = Object.values(active).filter(v => v && v !== active.q).length

  return (
    <div className="flex-1 overflow-y-auto px-4 pb-6">
      {activeCount > 0 && (
        <button
          onClick={() => SECTIONS.forEach(s => onChange(s.filterKey, undefined))}
          className="w-full text-xs text-indigo-600 hover:underline text-left mb-3"
        >
          Clear all filters
        </button>
      )}

      {SECTIONS.map(({ label, optionKey, filterKey }) => {
        const values = options[optionKey]
        if (!values || values.length === 0) return null
        const current = active[filterKey]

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
                  className={`text-xs px-2.5 py-1 rounded-full border transition-colors ${
                    current === val
                      ? 'bg-indigo-600 text-white border-indigo-600'
                      : 'bg-white text-gray-600 border-gray-200 hover:border-indigo-300'
                  }`}
                >
                  {val}
                </button>
              ))}
            </div>
          </div>
        )
      })}
    </div>
  )
}
