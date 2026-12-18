import { defineStore } from "pinia";
import { computed, ref } from "vue";

import { ApiError, apiRequest, setCsrfToken } from "@/api/client";
import type { SessionResponse, User } from "@/api/types";

export const useAuthStore = defineStore("auth", () => {
  const user = ref<User | null>(null);
  const csrfToken = ref("");
  const initialized = ref(false);
  const restoreError = ref("");
  const isAuthenticated = computed(() => user.value !== null);
  const isAdmin = computed(() => user.value?.role === "admin");

  function applySession(payload: SessionResponse): void {
    user.value = payload.user;
    csrfToken.value = payload.csrf_token;
    setCsrfToken(payload.csrf_token);
    initialized.value = true;
    restoreError.value = "";
  }

  function clearSession(): void {
    user.value = null;
    csrfToken.value = "";
    setCsrfToken(null);
  }

  async function restore(): Promise<void> {
    if (initialized.value) return;
    restoreError.value = "";
    try {
      const payload = await apiRequest<SessionResponse>("/auth/me");
      applySession(payload);
    } catch (error) {
      clearSession();
      initialized.value = true;
      if (error instanceof Error && !(error instanceof ApiError && error.status === 401)) {
        restoreError.value = error.message;
      }
    }
  }

  async function login(email: string, password: string): Promise<void> {
    const payload = await apiRequest<SessionResponse>("/auth/login", {
      method: "POST",
      body: { email, password },
    });
    applySession(payload);
  }

  async function register(payload: {
    email: string;
    username: string;
    display_name: string;
    password: string;
  }): Promise<void> {
    const session = await apiRequest<SessionResponse>("/auth/register", {
      method: "POST",
      body: payload,
    });
    applySession(session);
  }

  async function logout(): Promise<void> {
    try {
      await apiRequest<void>("/auth/logout", { method: "POST" });
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        // 会话已在服务端失效；只清理确认已无效的本地状态。
        clearSession();
        return;
      }
      // 网络错误/CSRF 失败时服务端会话可能仍有效：保留登录态并让界面显示失败。
      throw error;
    }
    clearSession();
  }

  async function updateProfile(payload: {
    display_name?: string;
    bio?: string | null;
    timezone?: string;
  }): Promise<User> {
    const updated = await apiRequest<User>("/users/me", { method: "PATCH", body: payload });
    if (user.value) user.value = updated;
    return updated;
  }

  return {
    user,
    csrfToken,
    initialized,
    restoreError,
    isAuthenticated,
    isAdmin,
    restore,
    login,
    register,
    logout,
    updateProfile,
  };
});
