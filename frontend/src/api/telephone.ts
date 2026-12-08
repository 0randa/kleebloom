import { apiGet, apiPost } from './client'
import type { TelephoneRoom, TelephoneRoomSummary } from '../types'

export function createRoom(): Promise<TelephoneRoomSummary> {
  return apiPost<TelephoneRoomSummary>('/rooms')
}

export function joinRoom(code: string): Promise<TelephoneRoomSummary> {
  return apiPost<TelephoneRoomSummary>(`/rooms/${encodeURIComponent(code.trim().toUpperCase())}/join`)
}

export function getRoom(code: string): Promise<TelephoneRoom> {
  return apiGet<TelephoneRoom>(`/rooms/${encodeURIComponent(code)}`)
}
