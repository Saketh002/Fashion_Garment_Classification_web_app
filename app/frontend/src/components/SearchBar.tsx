interface Props {
  onSearch: (q: string) => void
}

export default function SearchBar({ onSearch }: Props) {
  return (
    <input
      type="text"
      onChange={e => onSearch(e.target.value)}
      placeholder="Search garments…"
      className="w-full px-3 py-2 text-sm border border-gray-200 rounded-lg bg-gray-50 focus:outline-none focus:ring-2 focus:ring-indigo-300"
    />
  )
}
