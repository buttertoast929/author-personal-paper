<script setup lang="ts">
import { computed, nextTick, reactive, ref, watch } from "vue";
import { useRoute } from "vue-router";

import { apiRequest } from "@/api/client";
import type {
  Echo,
  EchoTreeResponse,
  OriginDetail,
  Visibility,
} from "@/api/types";
import EchoNode from "@/components/EchoNode.vue";
import { useAuthStore } from "@/stores/auth";
import { rememberOriginView } from "@/utils/recentViews";
import {
  authorLabel,
  authorizationLabel,
  formatDateTime,
  formatHistoricalTime,
  fromLocalInput,
  lifecycleLabel,
  moderationLabel,
  statusTone,
  visibilityLabel,
} from "@/utils/format";

const route = useRoute();
const auth = useAuthStore();
const origin = ref<OriginDetail | null>(null);
const tree = ref<EchoTreeResponse | null>(null);
const loading = ref(true);
const error = ref("");
const actionMessage = ref("");
const actionError = ref("");
const busy = ref(false);
const treeOffset = ref(0);
const treeLimit = 12;
const replyTarget = ref<Echo | null>(null);
const replySection = ref<HTMLElement | null>(null);
const echoForm = reactive({
  body: "",
  visibility: "private" as Visibility,
  isAnonymous: false,
  publishAtLocal: "",
  membersText: "",
});
const viewsRecorded = new Set<string>();

const originId = computed(() => String(route.params.id ?? ""));
const timeZone = computed(() => auth.user?.timezone ?? "Asia/Shanghai");
// 公开访客收不到 management，但公开详情本身只可能是 active；所有者/管理员会收到真实生命周期。
const originIsActive = computed(
  () => origin.value !== null && (!origin.value.management || origin.value.management.lifecycle_status === "active"),
);
const canReply = computed(() => auth.isAuthenticated && originIsActive.value);
const sourceLabel = computed(() =>
  origin.value?.source_type === "historical_message" ? "历史留言 / 旧信" : "此刻写下的文字",
);

function splitIdentifiers(value: string): string[] {
  return value
    .split(/[\n,，]+/)
    .map((item) => item.trim())
    .filter(Boolean);
}

async function load(showLoading = true): Promise<void> {
  if (!originId.value) return;
  if (showLoading) loading.value = true;
  error.value = "";
  try {
    const [detail, treeData] = await Promise.all([
      apiRequest<OriginDetail>(`/origins/${originId.value}`),
      apiRequest<EchoTreeResponse>(
        `/origins/${originId.value}/echoes?limit=${treeLimit}&offset=${treeOffset.value}&max_depth=20`,
      ),
    ]);
    origin.value = detail;
    tree.value = treeData;
    if (detail.published_at && !viewsRecorded.has(detail.id)) {
      viewsRecorded.add(detail.id);
      rememberOriginView(detail.id);
      if (auth.isAuthenticated) {
        void apiRequest<void>("/pool/views", {
          method: "POST",
          body: { origin_id: detail.id },
        }).catch(() => undefined);
      }
    }
  } catch (caught) {
    origin.value = null;
    error.value =
      caught instanceof Error
        ? `${caught.message} 它可能尚未公开、已被撤回，或你没有查看权限。`
        : "原声加载失败，请稍后重试。";
  } finally {
    loading.value = false;
  }
}

watch(
  () => route.params.id,
  () => {
    treeOffset.value = 0;
    actionMessage.value = "";
    actionError.value = "";
    replyTarget.value = null;
    void load();
  },
  { immediate: true },
);

async function changeTreePage(delta: number): Promise<void> {
  treeOffset.value = Math.max(0, treeOffset.value + delta);
  await load(false);
}

async function performAction(path: string, body: unknown, successMessage: string): Promise<void> {
  busy.value = true;
  actionError.value = "";
  actionMessage.value = "";
  try {
    await apiRequest(path, { method: "POST", body });
    actionMessage.value = successMessage;
    await load(false);
  } catch (caught) {
    actionError.value = caught instanceof Error ? caught.message : "操作没有完成，请稍后重试。";
  } finally {
    busy.value = false;
  }
}

async function submitReview(): Promise<void> {
  await performAction(
    `/origins/${originId.value}/submit`,
    undefined,
    "已提交管理员审核。审核通过后，仍需有效授权并到达计划公开时间才会公开。",
  );
}

async function confirmAuthorization(): Promise<void> {
  await performAction(
    `/origins/${originId.value}/authorizations`,
    { scope: "public_display", evidence_ref: "网页内作者明确确认" },
    "公开授权已确认。只有审核通过且到达计划公开时间，才会真正公开。",
  );
}

async function revokeAuthorization(): Promise<void> {
  if (!window.confirm("撤回公开授权后，这段原声和其下的回声会立即停止公开展示。确定撤回吗？")) return;
  await performAction(
    `/origins/${originId.value}/authorizations/revoke`,
    { scope: "public_display", reason: "作者在网页内撤回公开授权" },
    "公开授权已撤回，公开内容已立即停止展示。",
  );
}

async function archiveOrigin(): Promise<void> {
  if (!window.confirm("归档后这段原声不再公开展示，也无法继续编辑。确定归档吗？")) return;
  await performAction(
    `/origins/${originId.value}/archive`,
    undefined,
    "原声已归档，不再公开展示。",
  );
}

function startReply(echo: Echo): void {
  replyTarget.value = echo;
  nextTick(() => {
    if (replySection.value && typeof replySection.value.scrollIntoView === "function") {
      replySection.value.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  });
}

async function submitEcho(): Promise<void> {
  actionError.value = "";
  actionMessage.value = "";
  if (!echoForm.body.trim()) {
    actionError.value = "请先写下回声正文。";
    return;
  }
  if (echoForm.publishAtLocal && !fromLocalInput(echoForm.publishAtLocal)) {
    actionError.value = "计划公开时间格式不正确。";
    return;
  }
  if (echoForm.visibility === "selected" && splitIdentifiers(echoForm.membersText).length === 0) {
    actionError.value = "指定成员可见时，至少填写一位成员的邮箱或用户名。";
    return;
  }
  busy.value = true;
  try {
    const created = await apiRequest<Echo>(`/origins/${originId.value}/echoes`, {
      method: "POST",
      body: {
        body: echoForm.body.trim(),
        parent_echo_id: replyTarget.value?.id ?? null,
        visibility: echoForm.visibility,
        is_anonymous: echoForm.isAnonymous,
        publish_at: fromLocalInput(echoForm.publishAtLocal),
        member_identifiers:
          echoForm.visibility === "selected" ? splitIdentifiers(echoForm.membersText) : [],
      },
    });
    const status = created.management ? moderationLabel(created.management.moderation_status) : "待审核";
    actionMessage.value = `回声已保存（${status}）。${replyTarget.value ? "这是一条回复；" : ""}当前状态为“${status}”，${created.is_due ? "审核通过后按可见范围公开。" : "到约定时间且审核通过后才会公开。"}可在“我的回声”中查看状态。`;
    echoForm.body = "";
    echoForm.visibility = "private";
    echoForm.isAnonymous = false;
    echoForm.publishAtLocal = "";
    echoForm.membersText = "";
    replyTarget.value = null;
    await load(false);
  } catch (caught) {
    actionError.value = caught instanceof Error ? caught.message : "回声保存失败，请稍后重试。";
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <section class="content-page">
    <p v-if="loading" class="loading-line" role="status">正在展开这封写给时间的信……</p>
    <div v-else-if="error" class="empty-state empty-state--error" role="alert">
      <span aria-hidden="true">✉</span>
      <h1>暂时读不到这段原声</h1>
      <p>{{ error }}</p>
      <RouterLink class="button button--paper" :to="{ name: 'origins' }">回到公开原声</RouterLink>
    </div>

    <template v-else-if="origin">
      <p class="breadcrumb">
        <RouterLink :to="{ name: 'origins' }">← 公开原声</RouterLink>
        <span>/</span>
        <span>{{ origin.title }}</span>
      </p>

      <p v-if="actionMessage" class="form-message form-message--success" role="status">{{ actionMessage }}</p>
      <p v-if="actionError" class="form-message form-message--error" role="alert">{{ actionError }}</p>

      <div class="detail-layout" :class="{ 'detail-layout--single': !origin.management }">
        <article class="paper-sheet">
          <div class="paper-sheet__top">
            <span>{{ sourceLabel }}</span>
            <span v-if="origin.is_anonymous" class="status-tag status-tag--warm">匿名显示</span>
          </div>
          <h1>{{ origin.title }}</h1>
          <p class="paper-sheet__byline">{{ authorLabel(origin.author, origin.is_anonymous) }}</p>
          <div class="paper-sheet__times">
            <span><small>写下的时间</small>{{ formatHistoricalTime(origin.content_time) }}</span>
            <span><small>数字化时间</small>{{ formatDateTime(origin.digitized_at, timeZone) }}</span>
            <span><small>存入时间</small>{{ formatDateTime(origin.created_at, timeZone) }}</span>
            <span v-if="origin.published_at"><small>公开时间</small>{{ formatDateTime(origin.published_at, timeZone) }}</span>
          </div>
          <div v-if="origin.tags.length" class="tag-row tag-row--paper" aria-label="主题标签">
            <span v-for="tag in origin.tags" :key="tag" class="tag-chip">#{{ tag }}</span>
          </div>
          <div class="paper-sheet__rule" aria-hidden="true"></div>
          <div class="paper-sheet__body">{{ origin.body }}</div>
          <footer class="paper-sheet__foot">
            <span>已有 {{ origin.echo_count }} 条可见回声</span>
            <RouterLink
              v-if="origin.is_owner && originIsActive"
              class="inline-link inline-link--small"
              :to="{ name: 'edit-origin', params: { id: origin.id } }"
            >
              编辑这段原声
            </RouterLink>
          </footer>
        </article>

        <aside v-if="origin.management" class="management-panel" aria-labelledby="origin-status-title">
          <p class="eyebrow">这封信的此刻</p>
          <h2 id="origin-status-title">{{ origin.is_owner ? "管理我的原声" : "管理员查看状态" }}</h2>
          <dl class="status-list">
            <div>
              <dt>生命周期</dt>
              <dd><span class="status-tag" :class="`status-tag--${statusTone(origin.management.lifecycle_status)}`">{{ lifecycleLabel(origin.management.lifecycle_status) }}</span></dd>
            </div>
            <div>
              <dt>内容审核</dt>
              <dd><span class="status-tag" :class="`status-tag--${statusTone(origin.management.moderation_status)}`">{{ moderationLabel(origin.management.moderation_status) }}</span></dd>
            </div>
            <div>
              <dt>公开授权</dt>
              <dd><span class="status-tag" :class="`status-tag--${statusTone(origin.management.authorization_status)}`">{{ authorizationLabel(origin.management.authorization_status) }}</span></dd>
            </div>
            <div>
              <dt>期望可见范围</dt>
              <dd>{{ visibilityLabel(origin.management.visibility) }}</dd>
            </div>
            <div>
              <dt>计划公开时间</dt>
              <dd>{{ formatDateTime(origin.publish_at, timeZone) }}</dd>
            </div>
            <div v-if="origin.management.members.length">
              <dt>指定成员</dt>
              <dd>{{ origin.management.members.map((item) => item.display_name).join("、") }}</dd>
            </div>
          </dl>

          <p class="panel-note">
            公开条件缺一不可：<strong>有效授权 + 审核通过 + 已到公开时间 + 有效状态 + 可见范围为公开</strong>。
            正在等待时，访问详情会得到“找不到”，而不是提前泄露正文。
          </p>

          <p v-if="origin.can_manage && !originIsActive" class="field-hint">
            这段原声已归档，不能再编辑、提交审核、授权或留下新的回声。
          </p>
          <div v-else-if="origin.can_manage" class="action-stack">
            <p v-if="origin.management.visibility !== 'public'" class="field-hint">
              当前不是公开范围。要公开，请先在“编辑原声”中改为公开，再完成审核与授权。
            </p>
            <button
              v-if="['changes_requested', 'rejected'].includes(origin.management.moderation_status)"
              class="button button--primary"
              type="button"
              :disabled="busy"
              @click="submitReview"
            >
              {{ origin.management.moderation_status === "rejected" ? "重新提交审核" : "修改后重新提交审核" }}
            </button>
            <p v-else-if="origin.management.moderation_status === 'pending'" class="field-hint">
              已处于待审核状态，请等待管理员在审核后台处理。
            </p>
            <p v-else class="field-hint">审核已通过。若修改正文、标题、来源或历史时间，需要重新审核。</p>

            <button
              v-if="origin.management.authorization_status !== 'granted'"
              class="button button--paper"
              type="button"
              :disabled="busy"
              @click="confirmAuthorization"
            >
              确认公开授权
            </button>
            <button
              v-else
              class="button button--danger-quiet"
              type="button"
              :disabled="busy"
              @click="revokeAuthorization"
            >
              撤回公开授权
            </button>
            <button class="button button--danger-quiet" type="button" :disabled="busy" @click="archiveOrigin">
              归档这段原声
            </button>
          </div>
          <RouterLink v-else-if="auth.isAdmin" class="button button--primary" :to="{ name: 'admin' }">
            前往审核后台处理
          </RouterLink>
        </aside>
      </div>

      <section class="echo-section" aria-labelledby="echo-tree-title">
        <div class="section-heading">
          <div>
            <p class="eyebrow">回声关系 · ECHO CHAIN</p>
            <h2 id="echo-tree-title">被听见过，也被认真回答过</h2>
          </div>
          <p class="section-heading__note">
            这里只显示你有权看到的回声节点。待审核、私有、未到时间或被隐藏父节点之下的内容都不会出现；
            树状缩进表示回复关系，最多展示 20 层。
          </p>
        </div>

        <div v-if="tree && tree.total === 0" class="empty-state empty-state--compact">
          <span aria-hidden="true">◌</span>
          <h3>还没有可以听见的回声</h3>
          <p v-if="auth.isAuthenticated">成为第一个回应这段原声的人吧。</p>
          <p v-else>
            <RouterLink :to="{ name: 'login', query: { redirect: route.fullPath } }" class="inline-link">登录</RouterLink>
            后可以留下回声。
          </p>
        </div>

        <div v-else-if="tree" class="echo-tree">
          <EchoNode
            v-for="echo in tree.items"
            :key="echo.id"
            :echo="echo"
            :can-reply="canReply"
            @reply="startReply"
          />
        </div>

        <div v-if="tree && tree.root_total > treeLimit" class="pagination">
          <button class="button button--paper" type="button" :disabled="treeOffset === 0" @click="changeTreePage(-treeLimit)">
            ← 上一页
          </button>
          <span>已显示 {{ treeOffset + 1 }}–{{ Math.min(treeOffset + treeLimit, tree.root_total) }} / {{ tree.root_total }} 个根回声</span>
          <button
            class="button button--paper"
            type="button"
            :disabled="treeOffset + treeLimit >= tree.root_total"
            @click="changeTreePage(treeLimit)"
          >
            下一页 →
          </button>
        </div>

        <div ref="replySection" class="echo-composer-wrap">
          <div v-if="!auth.isAuthenticated" class="notice">
            <p>
              <RouterLink class="inline-link inline-link--small" :to="{ name: 'login', query: { redirect: route.fullPath } }">
                登录
              </RouterLink>
              后可以留下一段回声，也可以把回声设为未来的时间胶囊。
            </p>
          </div>
          <p v-else-if="!originIsActive" class="notice notice--warm">
            这段原声已归档，不能再留下回声。
          </p>
          <form v-else class="form-card form-stack" @submit.prevent="submitEcho">
            <div class="echo-composer__heading">
              <div>
                <p class="eyebrow">{{ replyTarget ? "回复回声" : "留下回声" }}</p>
                <h3>{{ replyTarget ? "回到这条回声身边" : "你想对这段原声说什么？" }}</h3>
              </div>
              <button v-if="replyTarget" class="text-button" type="button" @click="replyTarget = null">
                取消回复，改为留下新的根回声
              </button>
            </div>
            <p v-if="replyTarget" class="notice notice--warm">
              正在回复：{{ replyTarget.body.slice(0, 80) }}{{ replyTarget.body.length > 80 ? "…" : "" }}（父回声不在这条新回声里重复复制；关系由后端 ID 保存。）
            </p>
            <div class="field">
              <label for="echo-body">回声正文</label>
              <textarea id="echo-body" v-model="echoForm.body" rows="5" maxlength="10000" placeholder="写下真诚的回应。新回声默认私有、待审核。" required></textarea>
            </div>
            <div class="form-grid form-grid--two">
              <div class="field">
                <label for="echo-visibility">希望谁可以看见</label>
                <select id="echo-visibility" v-model="echoForm.visibility">
                  <option value="private">私有（仅自己）</option>
                  <option value="selected">指定成员（原声作者始终可见）</option>
                  <option value="public">公开（审核通过且到时间后）</option>
                </select>
              </div>
              <div class="field">
                <label for="echo-publish-at">计划公开时间（可选）</label>
                <input id="echo-publish-at" v-model="echoForm.publishAtLocal" type="datetime-local" />
              </div>
            </div>
            <p class="field-hint">
              计划时间按你电脑的本地时区输入并转换为 UTC 保存。留空表示现在；即使到达时间，也仍需审核通过并满足可见范围。
            </p>
            <div v-if="echoForm.visibility === 'selected'" class="field">
              <label for="echo-members">指定成员</label>
              <textarea id="echo-members" v-model="echoForm.membersText" rows="2" placeholder="已注册成员的邮箱或用户名，每行一个"></textarea>
            </div>
            <label class="checkbox-field">
              <input v-model="echoForm.isAnonymous" type="checkbox" />
              <span>匿名显示（普通用户看不到你的真实姓名和用户名；管理员仍可见）</span>
            </label>
            <div class="form-actions">
              <button class="button button--primary" type="submit" :disabled="busy">
                {{ busy ? "正在保存……" : replyTarget ? "保存回复" : "留下这段回声" }}
              </button>
            </div>
          </form>
        </div>
      </section>
    </template>
  </section>
</template>
