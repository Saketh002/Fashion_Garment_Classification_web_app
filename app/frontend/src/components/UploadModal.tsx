import { useState, useRef, useCallback, useEffect } from 'react'
import { ImageRecord, uploadImage, getImage } from '../api/client'

interface Props {
  onClose: () => void
  onComplete: (img: ImageRecord) => void
}

type FileStatus = 'uploading' | 'classifying' | 'done' | 'error'

interface FileItem {
  key: string
  file: File
  status: FileStatus
  error?: string
}

export default function UploadModal({ onClose, onComplete }: Props) {
  const [items, setItems] = useState<FileItem[]>([])
  const [dragOver, setDragOver] = useState(false)
  const fileRef = useRef<HTMLInputElement>(null)
  const pollRefs = useRef<Record<string, ReturnType<typeof setInterval>>>({})
  const doneKeys = useRef<Set<string>>(new Set())   // guard against poll race

  const stopPoll = (key: string) => {
    if (pollRefs.current[key]) {
      clearInterval(pollRefs.current[key])
      delete pollRefs.current[key]
    }
  }

  useEffect(() => {
    return () => Object.keys(pollRefs.current).forEach(stopPoll)
  }, [])

  const setStatus = (key: string, status: FileStatus, error?: string) =>
    setItems(prev => prev.map(it => it.key === key ? { ...it, status, error } : it))

  const processFile = useCallback(async (item: FileItem) => {
    try {
      const img = await uploadImage(item.file)
      setStatus(item.key, 'classifying')

      pollRefs.current[item.key] = setInterval(async () => {
        try {
          const updated = await getImage(img.id)
          if (updated.classification_status === 'complete') {
            stopPoll(item.key)
            if (!doneKeys.current.has(item.key)) {
              doneKeys.current.add(item.key)
              setStatus(item.key, 'done')
              onComplete(updated)
            }
          } else if (updated.classification_status === 'failed') {
            stopPoll(item.key)
            setStatus(item.key, 'error', 'Classification failed')
          }
        } catch {
          stopPoll(item.key)
          setStatus(item.key, 'error', 'Connection lost')
        }
      }, 2000)
    } catch (e: unknown) {
      setStatus(item.key, 'error', e instanceof Error ? e.message : 'Upload failed')
    }
  }, [onComplete])

  const addFiles = useCallback((files: File[]) => {
    const allowed = files.filter(f => ['image/jpeg', 'image/png', 'image/webp'].includes(f.type))
    if (!allowed.length) return

    const newItems: FileItem[] = allowed.map(f => ({
      key: `${f.name}-${Date.now()}-${Math.random()}`,
      file: f,
      status: 'uploading',
    }))

    setItems(prev => [...prev, ...newItems])
    newItems.forEach(item => processFile(item))
  }, [processFile])

  const onFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files) addFiles(Array.from(e.target.files))
    e.target.value = ''
  }

  const done = items.filter(i => i.status === 'done').length
  const errors = items.filter(i => i.status === 'error').length
  const inProgress = items.filter(i => i.status === 'uploading' || i.status === 'classifying').length
  const total = items.length

  const statusBadge: Record<FileStatus, string> = {
    uploading:   'bg-blue-100 text-blue-700',
    classifying: 'bg-yellow-100 text-yellow-700',
    done:        'bg-green-100 text-green-700',
    error:       'bg-red-100 text-red-700',
  }
  const statusLabel: Record<FileStatus, string> = {
    uploading:   'Uploading…',
    classifying: 'Analyzing…',
    done:        'Done',
    error:       'Error',
  }

  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
      <div className="bg-white rounded-2xl shadow-xl w-full max-w-md flex flex-col max-h-[85vh]">
        {/* Header */}
        <div className="flex items-center justify-between p-5 border-b border-gray-100 shrink-0">
          <h2 className="text-base font-semibold text-gray-900">Upload Garment Images</h2>
          <button onClick={onClose} className="text-gray-400 hover:text-gray-600 text-xl leading-none">&times;</button>
        </div>

        <div className="p-5 flex flex-col gap-4 overflow-hidden">
          {/* Drop zone — always visible so user can add more */}
          <div
            className={`relative border-2 border-dashed rounded-xl py-7 text-center cursor-pointer transition-colors select-none ${
              dragOver ? 'border-indigo-400 bg-indigo-50' : 'border-gray-200 hover:border-indigo-300 hover:bg-gray-50'
            }`}
          >
            <input
              ref={fileRef}
              data-testid="file-input"
              type="file"
              accept="image/jpeg,image/png,image/webp"
              multiple
              className="absolute inset-0 opacity-0 w-full h-full cursor-pointer"
              onDragEnter={e => { e.preventDefault(); setDragOver(true) }}
              onDragOver={e => { e.preventDefault(); setDragOver(true) }}
              onDragLeave={() => setDragOver(false)}
              onDrop={() => setDragOver(false)}
              onChange={onFileChange}
            />
            <p className="text-2xl mb-2 pointer-events-none">📸</p>
            <p className="text-sm font-medium text-gray-700 pointer-events-none">
              {items.length === 0 ? 'Drop images or click to browse' : 'Drop more images or click to add'}
            </p>
            <p className="text-xs text-gray-400 mt-1 pointer-events-none">JPG, PNG, or WebP · max 10 MB each · multiple allowed</p>
          </div>

          {/* File list */}
          {items.length > 0 && (
            <div className="flex flex-col gap-1 overflow-y-auto max-h-56">
              {/* Summary bar */}
              <div className="flex items-center justify-between text-xs text-gray-500 mb-1 px-0.5">
                <span>{total} file{total !== 1 ? 's' : ''}</span>
                <span>
                  {done} done
                  {errors > 0 && <span className="text-red-500 ml-2">{errors} error{errors !== 1 ? 's' : ''}</span>}
                  {inProgress > 0 && <span className="text-blue-500 ml-2">{inProgress} processing</span>}
                </span>
              </div>

              {items.map(item => (
                <div key={item.key} className="flex items-center gap-2 py-1.5 px-2 rounded-lg bg-gray-50 text-sm">
                  <span className={`shrink-0 text-xs font-medium px-2 py-0.5 rounded-full ${statusBadge[item.status]}`}>
                    {statusLabel[item.status]}
                  </span>
                  <span className="truncate text-gray-700 flex-1">{item.file.name}</span>
                  {item.status === 'error' && (
                    <span className="shrink-0 text-xs text-red-500">{item.error}</span>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="px-5 pb-5 shrink-0">
          <button
            onClick={onClose}
            className={`w-full py-2 rounded-lg text-sm font-medium transition-colors ${
              inProgress > 0
                ? 'bg-gray-100 text-gray-500 hover:bg-gray-200'
                : 'bg-indigo-600 text-white hover:bg-indigo-700'
            }`}
          >
            {inProgress > 0 ? `Processing ${inProgress} image${inProgress !== 1 ? 's' : ''}… (close anyway)` : items.length === 0 ? 'Cancel' : 'Done'}
          </button>
        </div>
      </div>
    </div>
  )
}
