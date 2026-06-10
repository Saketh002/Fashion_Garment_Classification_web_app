import { ImageRecord, imageUrl } from '../api/client'

interface Props {
  image: ImageRecord
  onClick: () => void
}

export default function ImageCard({ image, onClick }: Props) {
  return (
    <div onClick={onClick} className="bg-white rounded-xl overflow-hidden shadow-sm border border-gray-100 cursor-pointer hover:shadow-md transition-shadow">
      <p className="p-3 text-sm text-gray-500 text-center truncate">{image.original_name}</p>
    </div>
  )
}
