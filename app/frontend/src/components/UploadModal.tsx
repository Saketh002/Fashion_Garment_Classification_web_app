import { ImageRecord } from '../api/client'

interface Props {
  onClose: () => void
  onComplete: (img: ImageRecord) => void
}

export default function UploadModal({ onClose }: Props) {
  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
      <div className="bg-white rounded-2xl p-6 w-full max-w-md">
        <h2 className="font-semibold mb-4">Upload Image</h2>
        <button onClick={onClose} className="text-sm text-gray-500 hover:text-gray-700">Close</button>
      </div>
    </div>
  )
}
