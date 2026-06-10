import { useState, useEffect } from 'react'
import {
  ImageRecord, Annotation, imageUrl,
  getAnnotations, createAnnotation, deleteAnnotation,
} from '../api/client'

interface Props {
  image: ImageRecord
  onClose: () => void
}

export default function AnnotationPanel({ image, onClose }: Props) {
  const [annotations, setAnnotations] = useState<Annotation[]>([])
  const [text, setText] = useState('')
  const [tags, setTags] = useState('')
  const [author, setAuthor] = useState('Designer')
  const [saving, setSaving] = useState(false)
  const attrs = image.attributes

  useEffect(() => {
    getAnnotations(image.id).then(setAnnotations).catch(console.error)
  }, [image.id])

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!text.trim()) return
    setSaving(true)
    try {
      const ann = await createAnnotation(
        image.id, text,
        tags.split(',').map(t => t.trim()).filter(Boolean),
        author,
      )
      setAnnotations(prev => [...prev, ann])
      setText('')
      setTags('')
    } finally {
      setSaving(false)
    }
  }

  const handleDelete = async (id: string) => {
    await deleteAnnotation(id)
    setAnnotations(prev => prev.filter(a => a.id !== id))
  }

  const Row = ({ label, value }: { label: string; value: string | null }) =>
    value ? (
      <div className="bg-gray-50 rounded-lg p-2">
        <p className="text-xs text-gray-400">{label}</p>
        <p className="text-sm font-medium text-gray-800 capitalize">{value}</p>
      </div>
    ) : null

  return (
    <div className="fixed inset-0 bg-black/50 flex justify-end z-50">
      <div className="w-full max-w-xl bg-white h-full flex flex-col shadow-xl">
        {/* Header */}
        <div className="flex items-center justify-between px-5 py-4 border-b border-gray-100 shrink-0">
          <h2 className="font-semibold text-gray-900 truncate mr-4">{image.original_name}</h2>
          <button onClick={onClose} className="text-gray-400 hover:text-gray-600 text-2xl leading-none">&times;</button>
        </div>

        {/* Scrollable content */}
        <div className="flex-1 overflow-y-auto p-5 space-y-6">
          {/* Image */}
          <img
            src={imageUrl(image.filename)}
            alt={image.original_name}
            className="w-full rounded-xl object-cover max-h-72"
          />

          {/* AI Description */}
          {image.ai_description && (
            <div>
              <span className="text-xs font-semibold text-indigo-700 bg-indigo-50 px-2 py-0.5 rounded-full">
                AI Description
              </span>
              <p className="mt-2 text-sm text-gray-700 leading-relaxed">{image.ai_description}</p>
            </div>
          )}

          {/* Structured Attributes */}
          {attrs && (
            <div>
              <h3 className="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-2">Attributes</h3>
              <div className="grid grid-cols-2 gap-2">
                <Row label="Type"      value={attrs.garment_type} />
                <Row label="Style"     value={attrs.style} />
                <Row label="Material"  value={attrs.material} />
                <Row label="Pattern"   value={attrs.pattern} />
                <Row label="Season"    value={attrs.season} />
                <Row label="Occasion"  value={attrs.occasion} />
                <Row label="Continent" value={attrs.location_continent} />
                <Row label="Country"   value={attrs.location_country} />
              </div>

              {attrs.color_palette.length > 0 && (
                <div className="mt-2">
                  <p className="text-xs text-gray-400 mb-1">Colors</p>
                  <div className="flex flex-wrap gap-1">
                    {attrs.color_palette.map((c, i) => (
                      <span key={i} className="text-xs bg-gray-100 text-gray-600 px-2 py-0.5 rounded-full">{c}</span>
                    ))}
                  </div>
                </div>
              )}

              {attrs.consumer_profile && (
                <div className="mt-2 bg-gray-50 rounded-lg p-2">
                  <p className="text-xs text-gray-400">Consumer Profile</p>
                  <p className="text-sm text-gray-800">{attrs.consumer_profile}</p>
                </div>
              )}

              {attrs.trend_notes && (
                <div className="mt-2 bg-gray-50 rounded-lg p-2">
                  <p className="text-xs text-gray-400">Trend Notes</p>
                  <p className="text-sm text-gray-800">{attrs.trend_notes}</p>
                </div>
              )}
            </div>
          )}

          {/* Annotations list */}
          <div>
            <h3 className="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-2">
              Annotations ({annotations.length})
            </h3>

            {annotations.length === 0 && (
              <p className="text-sm text-gray-400">No annotations yet — add one below.</p>
            )}

            <div className="space-y-2">
              {annotations.map(ann => (
                <div key={ann.id} className="bg-gray-50 rounded-lg p-3">
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 mb-1 flex-wrap">
                        <span className={`text-xs font-medium px-2 py-0.5 rounded-full ${
                          ann.is_ai_generated
                            ? 'bg-indigo-100 text-indigo-700'
                            : 'bg-emerald-100 text-emerald-700'
                        }`}>
                          {ann.is_ai_generated ? 'AI Generated' : 'Designer Note'}
                        </span>
                        {ann.created_by && (
                          <span className="text-xs text-gray-400">{ann.created_by}</span>
                        )}
                      </div>
                      <p className="text-sm text-gray-800">{ann.text}</p>
                      {ann.tags.length > 0 && (
                        <div className="flex flex-wrap gap-1 mt-1.5">
                          {ann.tags.map((tag, i) => (
                            <span key={i} className="text-xs text-gray-500 bg-white border border-gray-200 px-1.5 py-0.5 rounded">
                              #{tag}
                            </span>
                          ))}
                        </div>
                      )}
                    </div>
                    {!ann.is_ai_generated && (
                      <button
                        onClick={() => handleDelete(ann.id)}
                        className="text-gray-300 hover:text-red-400 text-xl leading-none shrink-0"
                      >
                        &times;
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Add annotation form */}
        <form onSubmit={handleAdd} className="p-4 border-t border-gray-100 bg-white space-y-2 shrink-0">
          <input
            value={author}
            onChange={e => setAuthor(e.target.value)}
            placeholder="Your name"
            className="w-full text-sm px-3 py-1.5 border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-300"
          />
          <textarea
            value={text}
            onChange={e => setText(e.target.value)}
            placeholder="Add a note…"
            rows={2}
            className="w-full text-sm px-3 py-1.5 border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-300 resize-none"
          />
          <input
            value={tags}
            onChange={e => setTags(e.target.value)}
            placeholder="Tags (comma separated)"
            className="w-full text-sm px-3 py-1.5 border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-300"
          />
          <button
            type="submit"
            disabled={!text.trim() || saving}
            className="w-full bg-indigo-600 text-white py-2 rounded-lg text-sm font-medium hover:bg-indigo-700 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
          >
            {saving ? 'Saving…' : 'Add Note'}
          </button>
        </form>
      </div>
    </div>
  )
}
