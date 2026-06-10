import { useState, useEffect, useCallback } from 'react'
import { ImageRecord, FilterOptions, ActiveFilters, listImages, getFilters } from './api/client'
import ImageGrid from './components/ImageGrid'
import FilterPanel from './components/FilterPanel'
import SearchBar from './components/SearchBar'
import UploadModal from './components/UploadModal'
import AnnotationPanel from './components/AnnotationPanel'

export default function App() {
  const [images, setImages] = useState<ImageRecord[]>([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(false)
  const [filters, setFilters] = useState<ActiveFilters>({})
  const [filterOptions, setFilterOptions] = useState<FilterOptions | null>(null)
  const [uploadOpen, setUploadOpen] = useState(false)
  const [selectedImage, setSelectedImage] = useState<ImageRecord | null>(null)

  const fetchImages = useCallback(async (active: ActiveFilters) => {
    setLoading(true)
    try {
      const result = await listImages(active)
      setImages(result.items)
      setTotal(result.total)
    } catch (e) {
      console.error(e)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { fetchImages(filters) }, [filters, fetchImages])

  useEffect(() => { getFilters().then(setFilterOptions).catch(console.error) }, [])

  // Poll while any image is still classifying
  useEffect(() => {
    const hasPending = images.some(img => img.classification_status === 'pending')
    if (!hasPending) return
    const timer = setInterval(() => fetchImages(filters), 3000)
    return () => clearInterval(timer)
  }, [images, filters, fetchImages])

  const handleSearch = useCallback((q: string) => {
    setFilters(prev => ({ ...prev, q: q || undefined }))
  }, [])

  const handleFilterChange = useCallback((key: string, value: string | undefined) => {
    setFilters(prev => ({ ...prev, [key]: value }))
  }, [])

  const handleUploadComplete = useCallback((img: ImageRecord) => {
    setUploadOpen(false)
    setImages(prev => [img, ...prev])
    setTotal(prev => prev + 1)
  }, [])

  const handleImageClick = useCallback((img: ImageRecord) => {
    setSelectedImage(img)
  }, [])

  const handlePanelClose = useCallback(() => {
    setSelectedImage(null)
    fetchImages(filters)
  }, [filters, fetchImages])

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

        <main className="flex-1 overflow-y-auto p-6">
          <ImageGrid images={images} loading={loading} onImageClick={handleImageClick} />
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
