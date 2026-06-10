interface Props {
  page: number
  totalPages: number
  onPageChange: (page: number) => void
  loading?: boolean
}

function buildPageList(current: number, total: number): (number | 'gap')[] {
  if (total <= 7) return Array.from({ length: total }, (_, i) => i + 1)

  const left = Math.max(2, current - 2)
  const right = Math.min(total - 1, current + 2)

  const pages: (number | 'gap')[] = [1]
  if (left > 2) pages.push('gap')
  for (let i = left; i <= right; i++) pages.push(i)
  if (right < total - 1) pages.push('gap')
  pages.push(total)
  return pages
}

export default function Pagination({ page, totalPages, onPageChange, loading }: Props) {
  if (totalPages <= 1) return null

  const pages = buildPageList(page, totalPages)

  return (
    <div className="flex items-center justify-center gap-1 pt-6 pb-2 select-none">
      <button
        onClick={() => onPageChange(page - 1)}
        disabled={page === 1 || loading}
        className="px-3 py-1.5 text-sm text-gray-600 hover:text-indigo-600 disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
      >
        ← Prev
      </button>

      {pages.map((p, i) =>
        p === 'gap' ? (
          <span key={`gap-${i}`} className="px-2 text-sm text-gray-400">…</span>
        ) : (
          <button
            key={p}
            onClick={() => onPageChange(p as number)}
            disabled={loading}
            className={`min-w-[2rem] h-8 px-1 text-sm rounded-md transition-colors disabled:cursor-not-allowed ${
              p === page
                ? 'bg-indigo-600 text-white font-medium shadow-sm'
                : 'text-gray-600 hover:bg-gray-100 disabled:opacity-50'
            }`}
          >
            {p}
          </button>
        )
      )}

      <button
        onClick={() => onPageChange(page + 1)}
        disabled={page === totalPages || loading}
        className="px-3 py-1.5 text-sm text-gray-600 hover:text-indigo-600 disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
      >
        Next →
      </button>
    </div>
  )
}
