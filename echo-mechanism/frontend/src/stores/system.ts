import { defineStore } from "pinia";
import { computed, ref } from "vue";

import { fetchHealth, HealthRequestError, type HealthResponse } from "@/api/health";

export const useSystemStore = defineStore("system", () => {
  const state = ref<"idle" | "loading" | "ready" | "error">("idle");
  const health = ref<HealthResponse | null>(null);
  const errorMessage = ref("");
  const isBusy = computed(() => state.value === "idle" || state.value === "loading");

  async function refresh(): Promise<void> {
    state.value = "loading";
    errorMessage.value = "";
    try {
      health.value = await fetchHealth();
      state.value = "ready";
    } catch (error) {
      health.value = null;
      state.value = "error";
      errorMessage.value =
        error instanceof HealthRequestError
          ? error.message
          : "检查服务状态时出现未知问题，请稍后重试。";
    }
  }

  return { state, health, errorMessage, isBusy, refresh };
});
