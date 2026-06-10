import { useState, useRef, useCallback } from 'react'
import { ImageRecord, uploadImage, getImage } from '../api/client'

interface Props {
  onClose: () => void
  onComplete: (img: ImageRecord) => void
}

type State = 'idle' | 'uploading' | 'classifying' | 'done' | 'error'

export default function UploadModal({ onClose, onComplete }: Props) {
  const [state, setState] = useState<State>('idle')
  const [dragOver, setDragOver] = useState(false)
  const [error, setError] = useState('')
  const fileRef = useRef<HTMLInputElement>(null)
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null)

  const stopPoll = () => { if (pollRef.current) clearInterval(pollRef.current) }

  const process = useCallback(async (file: File) => {
    setError('')
    setState('uploading')
    try {
      const img = await uploadImage(file)
      setState('classifying')
      pollRef.current = setInterval(async () => {
        try {
          const updated = await getImage(img.id)
          if (updated.classification_status === 'complete') {
            stopPoll()
            setState('done')
            setTimeout(() => onComplete(updated), 700)
          } else if (updated.classification_status === 'failed') {
            stopPoll()
            setState('error')
            setError('Classification failed — try a different image.')
          }
        } catch {
          stopPoll()
          setState('error')
          setError('Lost connection to server.')
        }
      }, 2000)
    } catch (e: unknown) {
      setState('error')
      setError(e instanceof Error ? e.message : 'Upload failed.')
    }
  }, [onComplete])

  const onDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault()
    setDragOver(false)
    const file = e.dataTransfer.files[0]
    if (file) process(file)
  }, [process])

  const onFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (file) process(file)
  }

  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
      <div className="bg-white rounded-2xl shadow-xl w-full max-w-md">
        <div className="flex items-center justify-between p-5 border-b border-gray-100">
          <h2 className="text-base font-semibold text-gray-900">Upload Garment Image</h2>
          <button onClick={onClose} className="text-gray-400 hover:text-gray-600 text-xl leading-none">&times;</button>
        </div>

        <div className="p-5">
          {state === 'idle' && (
            <div
              onDragOver={e => { e.preventDefault(); setDragOver(true) }}
              onDragLeave={() => setDragOver(false)}
              onDrop={onDrop}
              onClick={() => fileRef.current?.click()}
              className={`border-2 border-dashed rounded-xl p-10 text-center cursor-pointer transition-colors select-none ${
                dragOver ? 'border-indigo-400 bg-indigo-50' : 'border-gray-200 hover:border-indigo-300 hover:bg-gray-50'
              }`}
            >
              <p className="text-3xl mb-3">📸</p>
              <p className="text-sm font-medium text-gray-700">Drop an image or click to browse</p>
              <p className="text-xs text-gray-400 mt-1">JPG, PNG, or WebP · max 10 MB</p>
              <input
                ref={fileRef}
                type="file"
                accept="image/jpeg,image/png,image/webp"
                className="hidden"
                onChange={onFileChange}
              />
            </div>
          )}

          {state !== 'idle' && (
            <div className="flex flex-col items-center py-8 gap-4">
              {(state === 'uploading' || state === 'classifying') && (
                <div className="animate-spin rounded-full h-10 w-10 border-b-2 border-indigo-600" />
              )}
              {state === 'done' && <span className="text-5xl">✅</span>}
              {state === 'error' && <span className="text-5xl">❌</span>}

              <p className={`text-sm font-medium text-center ${state === 'error' ? 'text-red-600' : 'text-gray-700'}`}>
                {state === 'uploading' && 'Uploading image…'}
                {state === 'classifying' && 'Analyzing garment with AI…'}
                {state === 'done' && 'Classification complete!'}
                {state === 'error' && error}
              </p>

              {state === 'error' && (
                <button
                  onClick={() => { setState('idle'); setError('') }}
                  className="text-sm text-indigo-600 hover:underline"
                >
                  Try again
                </button>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
