export interface GarmentAttributes {
  garment_type: string | null
  style: string | null
  material: string | null
  color_palette: string[]
  pattern: string | null
  season: string | null
  occasion: string | null
  consumer_profile: string | null
  trend_notes: string | null
  location_continent: string | null
  location_country: string | null
  location_city: string | null
  year: number | null
  month: number | null
}

export interface ImageRecord {
  id: string
  filename: string
  original_name: string
  upload_timestamp: string
  classification_status: 'pending' | 'complete' | 'failed'
  ai_description: string | null
  attributes: GarmentAttributes | null
}

export interface Annotation {
  id: string
  image_id: string
  text: string
  tags: string[]
  is_ai_generated: boolean
  created_at: string
  created_by: string | null
}

export interface FilterOptions {
  garment_type: string[]
  style: string[]
  material: string[]
  color: string[]
  pattern: string[]
  season: string[]
  occasion: string[]
  consumer_profile: string[]
  location_continent: string[]
  location_country: string[]
  location_city: string[]
}

export interface ActiveFilters {
  q?: string
  garment_type?: string
  style?: string
  material?: string
  color?: string
  pattern?: string
  season?: string
  occasion?: string
  consumer_profile?: string
  trend_notes?: string
  continent?: string
  country?: string
  city?: string
}

export interface ImageListResponse {
  items: ImageRecord[]
  total: number
  page: number
  page_size: number
}

async function req<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(path, options)
  if (!res.ok) throw new Error(await res.text())
  return res.json() as Promise<T>
}

export function imageUrl(filename: string): string {
  return `/uploads/${filename}`
}

export async function listImages(filters: ActiveFilters = {}, page = 1): Promise<ImageListResponse> {
  const params = new URLSearchParams()
  Object.entries(filters).forEach(([k, v]) => { if (v) params.set(k, v) })
  params.set('page', String(page))
  return req<ImageListResponse>(`/api/images?${params}`)
}

export async function uploadImage(file: File): Promise<ImageRecord> {
  const form = new FormData()
  form.append('file', file)
  const res = await fetch('/api/images', { method: 'POST', body: form })
  if (!res.ok) throw new Error(await res.text())
  return res.json()
}

export async function getImage(id: string): Promise<ImageRecord> {
  return req<ImageRecord>(`/api/images/${id}`)
}

export async function getFilters(): Promise<FilterOptions> {
  return req<FilterOptions>('/api/filters')
}

export async function getAnnotations(imageId: string): Promise<Annotation[]> {
  return req<Annotation[]>(`/api/images/${imageId}/annotations`)
}

export async function createAnnotation(
  imageId: string, text: string, tags: string[], createdBy: string
): Promise<Annotation> {
  return req<Annotation>(`/api/images/${imageId}/annotations`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text, tags, created_by: createdBy }),
  })
}

export async function deleteAnnotation(id: string): Promise<void> {
  await fetch(`/api/annotations/${id}`, { method: 'DELETE' })
}

export async function deleteImage(id: string): Promise<void> {
  const res = await fetch(`/api/images/${id}`, { method: 'DELETE' })
  if (!res.ok) throw new Error(await res.text())
}

export async function retryClassification(id: string): Promise<ImageRecord> {
  return req<ImageRecord>(`/api/images/${id}/retry`, { method: 'POST' })
}
