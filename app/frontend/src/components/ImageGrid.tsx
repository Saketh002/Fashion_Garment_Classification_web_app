import { ImageRecord } from '../api/client'

interface Props {
  images: ImageRecord[]
  loading: boolean
  onImageClick: (img: ImageRecord) => void
}

export default function ImageGrid({ images, loading, onImageClick }: Props) {
  if (loading && images.length === 0) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-indigo-600" />
      </div>
    )
  }

  if (!loading && images.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center h-64 text-gray-400">
        <p className="text-4xl mb-3">👗</p>
        <p className="text-base font-medium">No garments yet</p>
        <p className="text-sm mt-1">Upload an image or clear your filters</p>
      </div>
    )
  }

  return (
    <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5 gap-4">
      {images.map(img => (
        <div
          key={img.id}
          onClick={() => onImageClick(img)}
          className="bg-white rounded-xl overflow-hidden shadow-sm border border-gray-100 cursor-pointer hover:shadow-md transition-shadow"
        >
          <p className="p-3 text-sm text-gray-500 text-center">{img.original_name}</p>
        </div>
      ))}
    </div>
  )
}
