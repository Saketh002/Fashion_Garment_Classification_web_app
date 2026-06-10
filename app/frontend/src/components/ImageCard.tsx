import { ImageRecord, imageUrl } from '../api/client'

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
}

export default function ImageCard({ image, onClick }: Props) {
  const attrs = image.attributes

  return (
    <div
      onClick={onClick}
      className="bg-white rounded-xl overflow-hidden shadow-sm border border-gray-100 cursor-pointer hover:shadow-md hover:-translate-y-0.5 transition-all"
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
      </div>

      <div className="p-3 space-y-1">
        <p className="text-sm font-medium text-gray-800 truncate">
          {attrs?.garment_type ?? image.original_name}
        </p>

        {attrs && (
          <>
            <p className="text-xs text-gray-400 truncate">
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
