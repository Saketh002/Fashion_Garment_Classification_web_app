import { useState } from 'react'
import { ImageRecord, imageUrl, deleteImage, retryClassification } from '../api/client'

const statusStyle: Record<string, string> = {
  pending: 'bg-yellow-100 text-yellow-700',
  complete: 'bg-green-100 text-green-700',
  failed: 'bg-red-100 text-red-700',
}

const statusLabel: Record<string, string> = {
  pending: 'Classifying…',
  complete: 'Ready',
  failed: 'Failed',
}

interface Props {
  image: ImageRecord
  onClick: () => void
  onDelete: (id: string) => void
  onRetry: (img: ImageRecord) => void
}

export default function ImageCard({ image, onClick, onDelete, onRetry }: Props) {
  const attrs = image.attributes
  const [confirming, setConfirming] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const [retrying, setRetrying] = useState(false)

  const handleDelete = async (e: React.MouseEvent) => {
    e.stopPropagation()
    if (!confirming) { setConfirming(true); return }
    setDeleting(true)
    try {
      await deleteImage(image.id)
      onDelete(image.id)
    } catch {
      setDeleting(false)
      setConfirming(false)
    }
  }

  const handleCancelDelete = (e: React.MouseEvent) => {
    e.stopPropagation()
    setConfirming(false)
  }

  const handleRetry = async (e: React.MouseEvent) => {
    e.stopPropagation()
    setRetrying(true)
    try {
      const updated = await retryClassification(image.id)
      onRetry(updated)
    } catch {
      // ignore — image stays failed
    } finally {
      setRetrying(false)
    }
  }

  return (
    <div
      onClick={onClick}
      className="group bg-white rounded-xl overflow-hidden shadow-sm border border-gray-100 cursor-pointer hover:shadow-md hover:-translate-y-0.5 transition-all"
    >
      <div className="aspect-square relative bg-gray-100 overflow-hidden">
        <img
          src={imageUrl(image.filename)}
          alt={image.original_name}
          className="w-full h-full object-cover"
        />
        <span className={`absolute top-2 left-2 text-xs font-medium px-2 py-0.5 rounded-full ${statusStyle[image.classification_status]}`}>
          {statusLabel[image.classification_status]}
        </span>

        {(image.classification_status === 'failed' ||
          (image.classification_status === 'pending' &&
            Date.now() - new Date(image.upload_timestamp).getTime() > 90_000)) && (
          <button
            onClick={handleRetry}
            disabled={retrying}
            title="Retry classification"
            className="absolute bottom-2 left-2 text-xs font-medium px-2 py-0.5 rounded-full bg-white/90 text-indigo-600 hover:bg-indigo-50 border border-indigo-200 disabled:opacity-50 transition-colors shadow-sm"
          >
            {retrying ? 'Retrying…' : '↻ Retry'}
          </button>
        )}

        {/* Delete button — visible on card hover */}
        {!confirming && (
          <button
            onClick={handleDelete}
            title="Delete image"
            className="absolute top-2 right-2 opacity-0 group-hover:opacity-100 bg-white/90 hover:bg-red-50 text-gray-400 hover:text-red-600 rounded-full w-7 h-7 flex items-center justify-center transition-all shadow-sm"
          >
            <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
            </svg>
          </button>
        )}

        {/* Confirm overlay */}
        {confirming && (
          <div
            onClick={e => e.stopPropagation()}
            className="absolute inset-0 bg-black/60 flex flex-col items-center justify-center gap-2 p-3"
          >
            <p className="text-white text-xs font-medium text-center">Delete this image?</p>
            <div className="flex gap-2">
              <button
                onClick={handleDelete}
                disabled={deleting}
                className="bg-red-600 hover:bg-red-700 text-white text-xs font-medium px-3 py-1.5 rounded-lg disabled:opacity-50 transition-colors"
              >
                {deleting ? 'Deleting…' : 'Yes, delete'}
              </button>
              <button
                onClick={handleCancelDelete}
                className="bg-white hover:bg-gray-100 text-gray-700 text-xs font-medium px-3 py-1.5 rounded-lg transition-colors"
              >
                Cancel
              </button>
            </div>
          </div>
        )}
      </div>

      <div className="p-3 space-y-1">
        <p className="text-sm font-medium text-gray-800 truncate capitalize">
          {attrs?.garment_type ?? image.original_name}
        </p>

        {attrs && (
          <>
            <p className="text-xs text-gray-400 truncate capitalize">
              {[attrs.style, attrs.occasion].filter(Boolean).join(' · ')}
            </p>

            {attrs.color_palette.length > 0 && (
              <div className="flex flex-wrap gap-1 pt-1">
                {attrs.color_palette.slice(0, 4).map((c, i) => (
                  <span key={i} className="text-xs bg-gray-100 text-gray-600 px-1.5 py-0.5 rounded">
                    {c}
                  </span>
                ))}
              </div>
            )}
          </>
        )}
      </div>
    </div>
  )
}
