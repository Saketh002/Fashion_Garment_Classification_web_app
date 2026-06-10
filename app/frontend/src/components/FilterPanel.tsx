import { FilterOptions, ActiveFilters } from '../api/client'

interface Props {
  options: FilterOptions
  active: ActiveFilters
  onChange: (key: string, value: string | undefined) => void
}

export default function FilterPanel({ options, active, onChange }: Props) {
  return (
    <div className="p-4 text-sm text-gray-400">
      Filters loading…
    </div>
  )
}
