<script setup lang="ts">
import { computed, onMounted, reactive, ref } from "vue";

import { apiRequest } from "@/api/client";
import type {
  AdminOverview,
  DiscoveryRules,
  DiscoveryWeights,
  Echo,
  OriginDetail,
} from "@/api/types";
import {
  authorLabel,
  formatDateTime,
  moderationLabel,
  visibilityLabel,
} from "@/utils/format";
import packageInfo from "../../package.json";

const appVersion = packageInfo.version;
const apiDocsUrl = import.meta.env.VITE_API_DOCS_URL ?? "http://127.0.0.1:8000/docs";
const overview = ref<AdminOverview | null>(null);
const loading = ref(true);
const error = ref("");
const message = ref("");
const busyKey = ref("");
const originReasons = reactive<Record<string, string>>({});
const echoReasons = reactive<Record<string, string>>({});
const rules = ref<DiscoveryRules | null>(null);
const weightForm = reactive<Record<string, number>>({
  unanswered: 30,
  historical_distance: 20,
  topic_preference: 15,
  long_undiscovered: 15,
  anniversary: 10,
  random_exploration: 10,
});
const weightKeys = [
  "unanswered",
  "historical_distance",
  "topic_preference",
  "long_undiscovered",
  "anniversary",
  "random_exploration",
];
const weightTotal = computed(() =>
  weightKeys.reduce((sum, key) => sum + (Number(weightForm[key]) || 0), 0),
);
const weightsSaving = ref(false);
const weightsMessage = ref("");
const weightsError = ref("");

function syncWeights(rulesData: DiscoveryRules): void {
  rules.value = rulesData;
  for (const key of weightKeys) {
    weightForm[key] = rulesData.weights[key as keyof DiscoveryWeights];
  }
}

async function load(): Promise<void> {
  error.value = "";
  try {
    const [overviewData, rulesData] = await Promise.all([
      apiRequest<AdminOverview>("/admin/overview"),
      apiRequest<DiscoveryRules>("/pool/rules"),
    ]);
    overview.value = overviewData;
    syncWeights(rulesData);
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "管理后台加载失败。";
  } finally {
    loading.value = false;
  }
}

async function saveWeights(): Promise<void> {
  weightsMessage.value = "";
  weightsError.value = "";
  if (weightTotal.value !== 100) {
    weightsError.value = "六项推荐权重之和必须为 100。";
    return;
  }
  weightsSaving.value = true;
  try {
    const updated = await apiRequest<DiscoveryRules>("/admin/discovery/weights", {
      method: "PUT",
      body: {
        unanswered: Number(weightForm.unanswered),
        historical_distance: Number(weightForm.historical_distance),
        topic_preference: Number(weightForm.topic_preference),
        long_undiscovered: Number(weightForm.long_undiscovered),
        anniversary: Number(weightForm.anniversary),
        random_exploration: Number(weightForm.random_exploration),
      },
    });
    syncWeights(updated);
    weightsMessage.value = "推荐权重已保存并写入审计；它只改变公开候选的排序，不影响任何权限判断。";
  } catch (caught) {
    weightsError.value = caught instanceof Error ? caught.message : "推荐权重保存失败。";
  } finally {
    weightsSaving.value = false;
  }
}

async function moderateOrigin(origin: OriginDetail, decision: string): Promise<void> {
  busyKey.value = `origin:${origin.id}`;
  error.value = "";
  message.value = "";
  try {
    await apiRequest(`/admin/origins/${origin.id}/moderation`, {
      method: "POST",
      body: { decision, reason: originReasons[origin.id]?.trim() || null },
    });
    message.value = `《${origin.title}》已记录审核结果：${moderationLabel(decision)}。`;
    originReasons[origin.id] = "";
    await load();
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "审核操作失败。";
  } finally {
    busyKey.value = "";
  }
}

async function moderateEcho(echo: Echo, decision: string): Promise<void> {
  busyKey.value = `echo:${echo.id}`;
  error.value = "";
  message.value = "";
  try {
    await apiRequest(`/admin/echoes/${echo.id}/moderation`, {
      method: "POST",
      body: { decision, reason: echoReasons[echo.id]?.trim() || null },
    });
    message.value = `回声已记录审核结果：${moderationLabel(decision)}。`;
    echoReasons[echo.id] = "";
    await load();
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "审核操作失败。";
  } finally {
    busyKey.value = "";
  }
}

onMounted(load);
</script>

<template>
  <section class="content-page">
    <p class="eyebrow">基础管理后台 · MODERATION</p>
    <h1>审核后台</h1>
    <p class="page-lead">
      审核、授权、生命周期、可见范围和时间是分开的状态。在这里通过审核，<strong>不等于</strong>自动获得作者授权；
      管理员也不能绕过作者撤回授权的决定。审核说明和决定会记入审核记录与审计。
    </p>
    <div class="action-row">
      <RouterLink class="button button--paper button--small" :to="{ name: 'archive-import' }">
        北秋档案批量导入 <span aria-hidden="true">→</span>
      </RouterLink>
      <span class="muted-text">独立私有档案库：先只读预览 manifest 与预处理输出，再确认导入；不是公开原声。</span>
    </div>

    <details class="admin-system-info">
      <summary>系统信息与开发资料（仅管理员可见）</summary>
      <div class="admin-system-info__body">
        <p class="muted-text">
          当前界面版本 v{{ appVersion }}。版本、开发阶段和接口资料只在管理员区域提供，普通用户页面用自然中文说明功能。
        </p>
        <a class="inline-link inline-link--small" :href="apiDocsUrl" target="_blank" rel="noopener noreferrer">
          查看接口文档 <span aria-hidden="true">↗</span>
        </a>
      </div>
    </details>

    <p v-if="message" class="form-message form-message--success" role="status">{{ message }}</p>
    <p v-if="error" class="form-message form-message--error" role="alert">{{ error }}</p>
    <p v-if="loading" class="loading-line" role="status">正在整理待审核队列……</p>

    <template v-else-if="overview">
      <div class="stat-grid">
        <div class="stat-card"><span>注册用户</span><strong>{{ overview.total_users }}</strong></div>
        <div class="stat-card"><span>原声总数</span><strong>{{ overview.total_origins }}</strong></div>
        <div class="stat-card"><span>回声总数</span><strong>{{ overview.total_echoes }}</strong></div>
        <div class="stat-card stat-card--warm"><span>待审核原声</span><strong>{{ overview.pending_origins.length }}</strong></div>
        <div class="stat-card stat-card--warm"><span>待审核回声</span><strong>{{ overview.pending_echoes.length }}</strong></div>
      </div>

      <section v-if="rules" class="admin-section" aria-labelledby="discovery-weights-title">
        <div class="section-heading">
          <div>
            <p class="eyebrow">回声池配置 · {{ rules.version }}</p>
            <h2 id="discovery-weights-title">推荐权重</h2>
          </div>
          <p class="section-heading__note">
            先做权限过滤，再按权重计算 0–100 的排序分。权限、授权、审核、公开时间与近期浏览去重不由这里控制。
            <RouterLink class="inline-link inline-link--small" :to="{ name: 'discovery-rules' }">查看完整规则</RouterLink>
          </p>
        </div>
        <p v-if="weightsMessage" class="form-message form-message--success" role="status">{{ weightsMessage }}</p>
        <p v-if="weightsError" class="form-message form-message--error" role="alert">{{ weightsError }}</p>
        <form class="form-card form-stack" @submit.prevent="saveWeights">
          <div class="form-grid form-grid--three">
            <div v-for="component in rules.components" :key="component.key" class="field">
              <label :for="`pool-weight-${component.key}`">{{ component.label }}</label>
              <input
                :id="`pool-weight-${component.key}`"
                v-model.number="weightForm[component.key]"
                type="number"
                min="0"
                max="100"
                step="1"
                :aria-describedby="`pool-weight-hint-${component.key}`"
              />
              <p :id="`pool-weight-hint-${component.key}`" class="field-hint">{{ component.description }}</p>
            </div>
          </div>
          <div class="action-row pool-weight-save-row">
            <strong :class="{ 'weight-total--invalid': weightTotal !== 100 }">合计：{{ weightTotal }}%</strong>
            <span class="muted-text">六项之和必须恰好为 100；初始权重为 30/20/15/15/10/10。</span>
            <button class="button button--primary button--small" type="submit" :disabled="weightsSaving || weightTotal !== 100">
              {{ weightsSaving ? "正在保存……" : "保存推荐权重" }}
            </button>
          </div>
        </form>
      </section>

      <section class="admin-section" aria-labelledby="pending-origins-title">
        <div class="section-heading">
          <div>
            <p class="eyebrow">原声审核队列</p>
            <h2 id="pending-origins-title">等待读一读的原声</h2>
          </div>
          <p class="section-heading__note">通过只代表内容审核通过；公开仍取决于作者授权、公开时间与有效性。</p>
        </div>
        <div v-if="overview.pending_origins.length === 0" class="empty-state empty-state--compact">
          <h3>没有待审核的原声</h3>
          <p>信箱暂时是空的。</p>
        </div>
        <div v-else class="stack-list">
          <article v-for="origin in overview.pending_origins" :key="origin.id" class="review-card">
            <div class="list-card__head">
              <div>
                <h3>
                  <RouterLink class="inline-link inline-link--small" :to="{ name: 'origin-detail', params: { id: origin.id } }">{{ origin.title }}</RouterLink>
                </h3>
                <p class="muted-text">
                  作者：{{ authorLabel(origin.author, origin.is_anonymous) }} ·
                  可见范围：{{ visibilityLabel(origin.management?.visibility ?? "") }} ·
                  授权：{{ origin.management?.authorization_status === "granted" ? "已确认" : "未确认" }} ·
                  {{ formatDateTime(origin.created_at) }}
                </p>
              </div>
              <span class="status-tag status-tag--warm">待审核</span>
            </div>
            <p class="review-card__body">{{ origin.body }}</p>
            <div class="field">
              <label :for="`origin-reason-${origin.id}`">审核说明（可选，会保存在审核记录中）</label>
              <input :id="`origin-reason-${origin.id}`" v-model="originReasons[origin.id]" maxlength="500" placeholder="例如：内容清晰，适合公开；或请作者补充历史来源。" />
            </div>
            <div class="action-row">
              <button class="button button--primary button--small" type="button" :disabled="busyKey === `origin:${origin.id}`" @click="moderateOrigin(origin, 'approved')">通过审核</button>
              <button class="button button--paper button--small" type="button" :disabled="busyKey === `origin:${origin.id}`" @click="moderateOrigin(origin, 'changes_requested')">退回修改</button>
              <button class="button button--danger-quiet button--small" type="button" :disabled="busyKey === `origin:${origin.id}`" @click="moderateOrigin(origin, 'rejected')">拒绝</button>
            </div>
          </article>
        </div>
      </section>

      <section class="admin-section" aria-labelledby="pending-echoes-title">
        <div class="section-heading">
          <div>
            <p class="eyebrow">回声审核队列</p>
            <h2 id="pending-echoes-title">等待被听见的回声</h2>
          </div>
          <p class="section-heading__note">匿名回声对普通用户隐藏作者，但管理员为履行职责仍可看到作者；不要把真实身份写到审核说明里。</p>
        </div>
        <div v-if="overview.pending_echoes.length === 0" class="empty-state empty-state--compact">
          <h3>没有待审核的回声</h3>
          <p>暂时没有人递来新的回声。</p>
        </div>
        <div v-else class="stack-list">
          <article v-for="echo in overview.pending_echoes" :key="echo.id" class="review-card">
            <div class="list-card__head">
              <div>
                <p class="muted-text">
                  {{ authorLabel(echo.author, echo.is_anonymous) }} · {{ echo.is_anonymous ? "匿名显示" : "实名显示" }} ·
                  {{ visibilityLabel(echo.management?.visibility ?? "") }} ·
                  {{ echo.parent_echo_id ? "回复回声" : "直接回应原声" }} ·
                  {{ echo.is_due ? "已到计划时间" : `计划 ${formatDateTime(echo.publish_at)} 公开` }}
                </p>
              </div>
              <span class="status-tag status-tag--warm">第 {{ echo.depth + 1 }} 层 · 待审核</span>
            </div>
            <p class="review-card__body">{{ echo.body }}</p>
            <div class="field">
              <label :for="`echo-reason-${echo.id}`">审核说明（可选）</label>
              <input :id="`echo-reason-${echo.id}`" v-model="echoReasons[echo.id]" maxlength="500" placeholder="例如：回应真诚，无隐私暴露。" />
            </div>
            <div class="action-row">
              <button class="button button--primary button--small" type="button" :disabled="busyKey === `echo:${echo.id}`" @click="moderateEcho(echo, 'approved')">通过审核</button>
              <button class="button button--paper button--small" type="button" :disabled="busyKey === `echo:${echo.id}`" @click="moderateEcho(echo, 'changes_requested')">退回修改</button>
              <button class="button button--danger-quiet button--small" type="button" :disabled="busyKey === `echo:${echo.id}`" @click="moderateEcho(echo, 'rejected')">拒绝</button>
            </div>
          </article>
        </div>
      </section>

      <section class="admin-section" aria-labelledby="admin-users-title">
        <div class="section-heading">
          <div>
            <p class="eyebrow">成员概览</p>
            <h2 id="admin-users-title">注册用户</h2>
          </div>
          <p class="section-heading__note">列表不包含密码哈希、会话令牌或 CSRF 令牌。第一名注册用户是本地引导管理员。</p>
        </div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>显示名称</th><th>用户名</th><th>邮箱</th><th>角色</th><th>加入时间</th></tr></thead>
            <tbody>
              <tr v-for="user in overview.users" :key="user.id">
                <td>{{ user.display_name }}</td>
                <td>@{{ user.username }}</td>
                <td>{{ user.email }}</td>
                <td>{{ user.role === "admin" ? "管理员" : "普通用户" }}</td>
                <td>{{ formatDateTime(user.created_at) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </template>
  </section>
</template>
