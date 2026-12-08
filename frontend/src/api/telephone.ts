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

// returns the room's round after this hand-in, which is one higher if it was the last of four
export function submitTurn(code: string, round: number, text: string): Promise<{ round: number }> {
  return apiPost<{ round: number }>(`/rooms/${encodeURIComponent(code)}/turns`, { round, text })
}
