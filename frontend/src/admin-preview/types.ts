export interface PreviewUser {
  id: string

  name: string

  username: string

  curso: string | null

  avatar_url: string | null

  role: string | number
}

export interface Product {
  id: string

  seller_id: string

  name: string

  brand: string | null

  description: string | null

  price: string | number

  stock: number

  badge: string | null

  image_url: string | null

  active: boolean
}

export interface ProductPage {
  items: Product[]

  next_cursor: string | null
}

export interface CartItem {
  id: string

  product_id: string

  product_name: string

  product_image: string | null

  unit_price: string | number

  quantity: number

  subtotal: string | number
}

export interface Cart {
  items: CartItem[]

  subtotal: string | number
}

export interface ShippingOption {
  service_name: string

  carrier: string

  price: string | number

  delivery_days: number
}

export interface ShippingQuote {
  destination_cep: string

  address_summary: string | null

  options: ShippingOption[]
}

export interface CouponResult {
  code: string

  valid: boolean

  discount_type: "percent" | "fixed" | null

  discount_value: string | number | null

  message: string | null
}

export interface CheckoutResult {
  order_id: string

  total: string | number

  payment_status: string

  payment_status_detail: string | null

  payment_method: string

  qr_code: string | null

  qr_code_base64: string | null

  ticket_url: string | null

  transaction_security_url: string | null
}

export interface OrderItem {
  product_id: string | null

  product_name: string

  unit_price: string | number

  quantity: number
}

export interface Order {
  id: string

  status: string

  total: string | number

  shipping_price?: string | number

  destination_cep?: string | null

  tracking_code?: string | null

  created_at: string

  items: OrderItem[]
}

export interface OrderHistoryEvent {
  status: string

  tracking_code: string | null

  note: string | null

  created_at: string
}

export interface OrderTracking {
  order_id: string

  current_status: string

  tracking_code: string | null

  history: OrderHistoryEvent[]
}

export interface PostAuthor {
  id: string

  name: string

  avatar_url: string | null
}

export interface PostCover {
  url: string

  media_type: "image" | "gif" | "video"

  mime_type: string
}

export interface FeedPost {
  id: string

  slug: string

  title: string

  subtitle: string | null

  cover: PostCover

  author: PostAuthor

  published_at: string

  comment_count: number

  like_count: number
}

export interface PostDetail extends Omit<FeedPost, "published_at"> {
  published_at: string | null

  content: string

  status: "draft" | "published"

  created_at: string | null

  updated_at: string | null
}

export interface FeedPage {
  items: FeedPost[]

  next_cursor: string | null
}

export interface Comment {
  id: string

  post_id: string

  author_id: string

  parent_id: string | null

  content: string | null

  is_deleted: boolean

  created_at: string

  updated_at: string

  author: PostAuthor
}

export interface CommentPage {
  items: Comment[]

  next_cursor: string | null
}

export interface MyPostPage {
  items: Array<Omit<FeedPost, "published_at"> & {
    status: "draft" | "published"

    created_at: string

    updated_at: string

    published_at: string | null
  }>

  next_cursor: string | null
}

export interface PostLikeResult {
  liked: boolean

  like_count: number
}

export interface PostUpload {
  post_id: string

  upload_id: string

  mime_type: string

  max_bytes: number
}

export interface ApiErrorShape {
  detail?: string
}
