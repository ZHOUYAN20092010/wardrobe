export type ItemStatus = 'owned' | 'wishlist'

export interface Item {
  id: number
  name: string
  status: ItemStatus
  category: string
  subcategory: string
  brand: string
  color: string
  size: string
  season: string
  occasion: string
  location: string
  price: number
  currency: string
  purchase_date: string
  source: string
  link: string
  image_path: string
  tags: string
  priority: number
  rating: number
  wear_count: number
  note: string
  created_at: string
  updated_at: string
}

export interface WearLog {
  id: number
  item_id: number
  worn_on: string
  note: string
  created_at: string
}

export interface Stats {
  owned_count: number
  wishlist_count: number
  owned_value: number
  wishlist_value: number
  total_wears: number
  by_category: Record<string, number>
  by_season: Record<string, number>
  by_location: Record<string, number>
  top_wishlist: Item[]
  never_worn: number
}

export interface Options {
  statuses: { value: ItemStatus; label: string }[]
  categories: string[]
  seasons: string[]
  occasions: string[]
  locations: string[]
  values: Record<string, string[]>
}
