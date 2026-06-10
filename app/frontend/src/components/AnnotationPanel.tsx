import { ImageRecord } from '../api/client'

interface Props {
  image: ImageRecord
  onClose: () => void
}

export default function AnnotationPanel({ image, onClose }: Props) {
  return (
    <div className="fixed inset-0 bg-black/50 flex justify-end z-50">
      <div className="w-full max-w-xl bg-white h-full p-4 overflow-y-auto">
        <div className="flex justify-between items-center mb-4">
          <h2 className="font-semibold">{image.original_name}</h2>
          <button onClick={onClose} className="text-gray-400 hover:text-gray-600 text-xl">&times;</button>
        </div>
        <p className="text-sm text-gray-500">Detail panel coming in next commit.</p>
      </div>
    </div>
  )
}
