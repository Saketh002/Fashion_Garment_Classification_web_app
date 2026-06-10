import { ImageRecord } from '../api/client'
import ImageCard from './ImageCard'

interface Props {
  images: ImageRecord[]
  loading: boolean
  onImageClick: (img: ImageRecord) => void
  onDeleteImage: (id: string) => void
  onRetryImage: (img: ImageRecord) => void
}

export default function ImageGrid({ images, loading, onImageClick, onDeleteImage, onRetryImage }: Props) {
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
        <p className="text-5xl mb-3">👗</p>
        <p className="text-base font-medium text-gray-500">No garments found</p>
        <p className="text-sm mt-1">Upload an image or clear your filters</p>
      </div>
    )
  }

  return (
    <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5 gap-4">
      {images.map(img => (
        <ImageCard key={img.id} image={img} onClick={() => onImageClick(img)} onDelete={onDeleteImage} onRetry={onRetryImage} />
      ))}
    </div>
  )
}
