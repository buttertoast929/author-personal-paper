<script setup lang="ts">
import { computed, onMounted, ref } from "vue";

import { apiRequest } from "@/api/client";
import type { DiscoveryRules, DiscoveryWeights } from "@/api/types";

const rules = ref<DiscoveryRules | null>(null);
const loading = ref(true);
const error = ref("");
const weightKeys: (keyof DiscoveryWeights)[] = [
  "unanswered",
  "historical_distance",
  "topic_preference",
  "long_undiscovered",
  "anniversary",
  "random_exploration",
];
const weightTotal = computed(() =>
  weightKeys.reduce((sum, key) => sum + (rules.value?.weights[key] ?? 0), 0),
);

async function load(): Promise<void> {
  loading.value = true;
  error.value = "";
  try {
    rules.value = await apiRequest<DiscoveryRules>("/pool/rules");
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "推荐规则加载失败。";
  } finally {
    loading.value = false;
  }
}

onMounted(load);
</script>

<template>
  <section class="content-page content-page--narrow">
    <p class="eyebrow">推荐规则 · DISCOVERY RULES</p>
    <h1>先有权限，才有推荐。</h1>
    <p class="page-lead">
      回声池的排序完全透明：不调用外部 AI，不使用向量数据库，不以点赞数或人气作为主要排序因素。
      权重只影响“已经通过权限过滤的公开原声”之间的先后，不能把私密、未授权、未审核或尚未公开的内容带进候选。
    </p>

    <p v-if="error" class="form-message form-message--error" role="alert">{{ error }}</p>
    <p v-if="loading" class="loading-line" role="status">正在读取当前推荐规则……</p>

    <template v-else-if="rules">
      <section class="rules-section" aria-labelledby="rules-steps-title">
        <div class="section-heading">
          <div>
            <p class="eyebrow">顺序不可交换</p>
            <h2 id="rules-steps-title">每次发现请求的五步</h2>
          </div>
          <p class="section-heading__note">候选集为空是正常结果，不会为了填满页面降低任何门槛。</p>
        </div>
        <ol class="rule-step-list">
          <li v-for="(step, index) in rules.steps" :key="step">
            <span class="rule-step-list__number">{{ String(index + 1).padStart(2, "0") }}</span>
            <p>{{ step }}</p>
          </li>
        </ol>
      </section>

      <section class="rules-section" aria-labelledby="rules-weights-title">
        <div class="section-heading">
          <div>
            <p class="eyebrow">当前生效 · {{ rules.version }}</p>
            <h2 id="rules-weights-title">六项权重（合计 {{ weightTotal }}%）</h2>
          </div>
          <p class="section-heading__note">管理员可以在审核后台调整；不是点赞或人气排名。</p>
        </div>
        <div class="rules-weight-grid">
          <article v-for="component in rules.components" :key="component.key" class="rule-weight-card">
            <div class="rule-weight-card__top">
              <h3>{{ component.label }}</h3>
              <strong>{{ component.weight }}%</strong>
            </div>
            <div class="rule-weight-bar" aria-hidden="true">
              <span :style="{ width: `${component.weight}%` }"></span>
            </div>
            <p>{{ component.description }}</p>
            <small v-if="component.weight !== component.default_weight">
              初始权重：{{ component.default_weight }}%
            </small>
          </article>
        </div>
      </section>

      <section class="rules-section" aria-labelledby="rules-params-title">
        <div class="section-heading">
          <div>
            <p class="eyebrow">可复现参数</p>
            <h2 id="rules-params-title">相同输入，可解释的结果</h2>
          </div>
        </div>
        <dl class="status-list status-list--inline rule-param-list">
          <div><dt>权限过滤</dt><dd>始终在评分前</dd></div>
          <div><dt>近期浏览去重窗口</dt><dd>{{ rules.recent_view_window_hours }} 小时</dd></div>
          <div><dt>历史距离参考年数</dt><dd>{{ rules.history_distance_years }} 年</dd></div>
          <div><dt>长时间未被发现参考天数</dt><dd>{{ rules.long_undiscovered_days }} 天</dd></div>
          <div><dt>主题偏好上限</dt><dd>{{ rules.max_topic_preferences }} 个标签</dd></div>
          <div><dt>随机方式</dt><dd>seed + ID 的 SHA-256，本地计算</dd></div>
        </dl>
        <div class="notice">
          <p>
            推荐分 = 六项“0 到 1 的分量 × 当前权重”之和，范围 0–100。若总分相同，用当次 seed 的稳定伪随机顺序打破平局；
            分页时重发同一个 seed 可以保持顺序稳定。“随机发现”模式不计算综合分，直接按 seed 伪随机排序。
          </p>
        </div>
      </section>

      <section class="rules-section" aria-labelledby="rules-notes-title">
        <div class="section-heading">
          <div>
            <p class="eyebrow">边界与诚实说明</p>
            <h2 id="rules-notes-title">这套规则不做什么</h2>
          </div>
        </div>
        <ul class="plain-list rule-note-list">
          <li v-for="note in rules.notes" :key="note">— {{ note }}</li>
        </ul>
      </section>

      <div class="form-actions">
        <RouterLink class="button button--primary" :to="{ name: 'echo-pool' }">
          去回声池看看 <span aria-hidden="true">→</span>
        </RouterLink>
        <RouterLink class="button button--paper" :to="{ name: 'origins' }">
          查看公开原声列表
        </RouterLink>
      </div>
    </template>
  </section>
</template>
