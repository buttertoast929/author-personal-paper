<script setup lang="ts">
import type { Echo } from "@/api/types";
import {
  authorLabel,
  formatDateTime,
  moderationLabel,
  visibilityLabel,
} from "@/utils/format";

defineOptions({ name: "EchoNode" });

defineProps<{ echo: Echo; canReply: boolean }>();
defineEmits<{ reply: [echo: Echo] }>();
</script>

<template>
  <article class="echo-node" :class="{ 'echo-node--mine': echo.is_mine }">
    <header class="echo-node__head">
      <div class="echo-node__author">
        <strong>{{ authorLabel(echo.author, echo.is_anonymous) }}</strong>
        <span v-if="echo.is_anonymous" class="status-tag status-tag--warm">匿名</span>
        <span v-if="echo.is_mine" class="status-tag">我的回声</span>
      </div>
      <time class="echo-node__time">{{ formatDateTime(echo.created_at) }}</time>
    </header>
    <p class="echo-node__body">{{ echo.body }}</p>
    <div class="echo-node__meta">
      <span v-if="echo.management" class="status-tag" :class="`status-tag--${echo.management.moderation_status}`">
        {{ moderationLabel(echo.management.moderation_status) }}
      </span>
      <span v-if="echo.management" class="status-tag status-tag--neutral">
        {{ visibilityLabel(echo.management.visibility) }}
      </span>
      <span v-if="echo.is_due && echo.published_at">
        公开于 {{ formatDateTime(echo.published_at) }}
      </span>
      <span v-else-if="!echo.is_due" class="echo-node__scheduled">
        约定于 {{ formatDateTime(echo.publish_at) }} 公开（尚未到公开时间）
      </span>
      <button v-if="canReply" class="text-button" type="button" @click="$emit('reply', echo)">
        回复这条回声
      </button>
    </div>

    <div v-if="echo.children.length" class="echo-node__children">
      <EchoNode
        v-for="child in echo.children"
        :key="child.id"
        :echo="child"
        :can-reply="canReply"
        @reply="$emit('reply', $event)"
      />
    </div>
  </article>
</template>
