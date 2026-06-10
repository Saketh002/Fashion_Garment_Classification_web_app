import { useState, useEffect, useCallback, useRef } from 'react'
import {
  ImageRecord, FilterOptions, ActiveFilters,
  listImages, getImage, getFilters,
} from './api/client'
import ImageGrid from './components/ImageGrid'
import FilterPanel from './components/FilterPanel'
import SearchBar from './components/SearchBar'
import UploadModal from './components/UploadModal'
import AnnotationPanel from './components/AnnotationPanel'
import Pagination from './components/Pagination'

const PAGE_SIZE = 24

export default function App() {
  const [images, setImages] = useState<ImageRecord[]>([])
  const [total, setTotal] = useState(0)
  const [totalPages, setTotalPages] = useState(1)
  const [page, setPage] = useState(1)
  const [loading, setLoading] = useState(false)
  const [filters, setFilters] = useState<ActiveFilters>({})
  const [filterOptions, setFilterOptions] = useState<FilterOptions | null>(null)
  const [uploadOpen, setUploadOpen] = useState(false)
  const [selectedImage, setSelectedImage] = useState<ImageRecord | null>(null)
  const filterSyncTimer = useRef<ReturnType<typeof setTimeout>>()
  const mainRef = useRef<HTMLElement>(null)

  const fetchPage = useCallback(async (active: ActiveFilters, pageNum: number) => {
    setLoading(true)
    try {
      const [result, opts] = await Promise.all([listImages(active, pageNum), getFilters()])
      setImages(result.items)
      setTotal(result.total)
      setTotalPages(Math.ceil(result.total / (result.page_size || PAGE_SIZE)))
      setFilterOptions(opts)
    } catch (e) {
      console.error(e)
    } finally {
      setLoading(false)
    }
  }, [])

  // When filters change always reset to page 1
  useEffect(() => {
    setPage(1)
    fetchPage(filters, 1)
  }, [filters, fetchPage])

  const handlePageChange = useCallback((newPage: number) => {
    setPage(newPage)
    fetchPage(filters, newPage)
    mainRef.current?.scrollTo({ top: 0, behavior: 'smooth' })
  }, [filters, fetchPage])

  // Poll only pending images individually — never resets the page
  useEffect(() => {
    const pending = images.filter(img => img.classification_status === 'pending')
    if (!pending.length) return

    const timer = setInterval(async () => {
      try {
        const updates = await Promise.all(pending.map(img => getImage(img.id)))
        setImages(prev => prev.map(img => updates.find(u => u.id === img.id) ?? img))
        if (updates.some(u => u.classification_status === 'complete')) {
          getFilters().then(setFilterOptions).catch(console.error)
        }
      } catch {
        // ignore transient errors
      }
    }, 3000)

    return () => clearInterval(timer)
  }, [images])

  const handleSearch = useCallback((q: string) => {
    setFilters(prev => ({ ...prev, q: q || undefined }))
  }, [])

  const handleFilterChange = useCallback((key: string, value: string | undefined) => {
    setFilters(prev => ({ ...prev, [key]: value }))
  }, [])

  const handleUploadComplete = useCallback((img: ImageRecord) => {
    // Prepend to current view; total will self-correct on next filter change
    setImages(prev => [img, ...prev.filter(i => i.id !== img.id)])
    setTotal(prev => prev + 1)
    clearTimeout(filterSyncTimer.current)
    filterSyncTimer.current = setTimeout(() => {
      getFilters().then(setFilterOptions).catch(console.error)
    }, 1500)
  }, [])

  const handleImageClick = useCallback((img: ImageRecord) => {
    setSelectedImage(img)
  }, [])

  // Close panel: only refresh the one image that was annotated.
  // Do NOT refetch the whole page — that would reset position.
  const handlePanelClose = useCallback(async () => {
    const id = selectedImage?.id
    setSelectedImage(null)
    if (id) {
      try {
        const updated = await getImage(id)
        setImages(prev => prev.map(i => i.id === id ? updated : i))
      } catch {
        // ignore
      }
    }
  }, [selectedImage])

  const handleDeleteImage = useCallback((id: string) => {
    setImages(prev => prev.filter(img => img.id !== id))
    setTotal(prev => Math.max(0, prev - 1))
    setSelectedImage(prev => (prev?.id === id ? null : prev))
    getFilters().then(setFilterOptions).catch(console.error)
  }, [])

  const handleRetryImage = useCallback((img: ImageRecord) => {
    setImages(prev => prev.map(i => i.id === img.id ? img : i))
  }, [])

  return (
    <div className="min-h-screen bg-gray-50 flex flex-col">
      <header className="bg-white border-b border-gray-200 px-6 py-4 flex items-center justify-between shrink-0">
        <div>
          <h1 className="text-xl font-semibold text-gray-900">Fashion Garment Library</h1>
          <p className="text-sm text-gray-400 mt-0.5">{total} garment{total !== 1 ? 's' : ''}</p>
        </div>
        <button
          onClick={() => setUploadOpen(true)}
          className="bg-indigo-600 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-indigo-700 transition-colors"
        >
          + Upload
        </button>
      </header>

      <div className="flex flex-1 overflow-hidden">
        <aside className="w-60 bg-white border-r border-gray-200 flex flex-col overflow-y-auto shrink-0">
          <div className="p-4 border-b border-gray-100">
            <SearchBar onSearch={handleSearch} />
          </div>
          {filterOptions && (
            <FilterPanel options={filterOptions} active={filters} onChange={handleFilterChange} />
          )}
        </aside>

        <main ref={mainRef} className="flex-1 overflow-y-auto p-6">
          <ImageGrid
            images={images}
            loading={loading}
            onImageClick={handleImageClick}
            onDeleteImage={handleDeleteImage}
            onRetryImage={handleRetryImage}
          />

          <Pagination
            page={page}
            totalPages={totalPages}
            onPageChange={handlePageChange}
            loading={loading}
          />
        </main>
      </div>

      {uploadOpen && (
        <UploadModal onClose={() => setUploadOpen(false)} onComplete={handleUploadComplete} />
      )}

      {selectedImage && (
        <AnnotationPanel image={selectedImage} onClose={handlePanelClose} />
      )}
    </div>
  )
}
