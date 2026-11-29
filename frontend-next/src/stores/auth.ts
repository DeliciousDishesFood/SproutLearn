import { session } from '@/lib/session'

/**
 * 认证状态唯一源仍是 lib/session.ts；store 只做命名层，避免 token/user 双份。
 */
export const authStore = session

export function useAuthStore() {
  return authStore
}
