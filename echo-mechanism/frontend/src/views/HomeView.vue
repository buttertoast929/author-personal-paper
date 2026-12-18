<script setup lang="ts">
import { storeToRefs } from "pinia";
import { computed, onMounted } from "vue";

import { useSystemStore } from "@/stores/system";

const system = useSystemStore();
const { state, health, errorMessage, isBusy } = storeToRefs(system);

const checkedAtText = computed(() => {
  if (!health.value) return "";
  const date = new Date(health.value.checked_at);
  if (Number.isNaN(date.getTime())) return health.value.checked_at;
  return new Intl.DateTimeFormat("zh-CN", {
    timeZone: "Asia/Shanghai",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false,
  }).format(date);
});

const databaseLabel = computed(() => {
  if (!health.value) return "";
  return health.value.database.dialect === "sqlite"
    ? "SQLite · 本地开发数据库"
    : health.value.database.dialect ?? "未知数据库";
});

onMounted(() => {
  void system.refresh();
});
</script>

<template>
  <div class="home">
    <section class="hero">
      <div class="hero__copy">
        <p class="eyebrow">
          <span class="eyebrow__rule" aria-hidden="true"></span>
          给时间的一封回信
        </p>
        <h1>回声</h1>
        <p class="hero__subtitle">有些声音，需要很久才能抵达。</p>
        <p class="hero__intro">
          一段文字被写下时，并不知道会在哪里被听见。这里保存原声，也收藏回应，
          让此刻与过去在一封迟到的信里相遇。
        </p>

        <div class="hero__actions" aria-label="开始使用回声机制">
          <RouterLink class="button button--primary" to="/echo-pool">
            寻找一段回声
            <span class="button__arrow" aria-hidden="true">→</span>
          </RouterLink>
          <RouterLink class="button button--paper" to="/origins/new">
            留下我的原声
          </RouterLink>
          <RouterLink class="button button--quiet" to="/capsules">
            查看我的时间胶囊
            <span class="button__arrow" aria-hidden="true">↗</span>
          </RouterLink>
        </div>

        <p class="hero__fineprint">
          <span class="tiny-dot" aria-hidden="true"></span>
          当前为 v0.3.0 · 阶段 3：回声池、随机发现、历史今天、标签与透明推荐已连接真实数据库。
        </p>
      </div>

      <aside class="letter-stack" aria-label="写在信纸上的回声寄语">
        <div class="letter-card">
          <div class="letter-card__head">
            <span>ECHO LETTER · NO. 001</span>
            <span class="letter-stamp" aria-hidden="true">回声</span>
          </div>
          <p class="letter-card__salutation">致，尚未谋面的你：</p>
          <blockquote>
            愿每一个认真写下的字，<br />
            都能穿过漫长的安静，<br />
            在某一天，被温柔地读懂。
          </blockquote>
          <div class="letter-card__sign">
            <span class="signature-line" aria-hidden="true"></span>
            <span>回声邮局 · 留存</span>
          </div>
          <div class="letter-card__foot">
            <span>TO BE CONTINUED, IN TIME.</span>
            <span aria-hidden="true">✉</span>
          </div>
        </div>
        <div class="letter-shadow" aria-hidden="true"></div>
      </aside>
    </section>

    <section class="system-section" aria-labelledby="system-heading">
      <div class="section-heading">
        <div>
          <p class="eyebrow">此刻 · NOW</p>
          <h2 id="system-heading">这里的回声，已经准备好被听见了吗？</h2>
        </div>
        <p class="section-heading__note">
          下方的状态直接来自后端健康检查。它检查服务是否响应、数据库能否连接，
          以及数据库结构是否已升级到当前版本。
        </p>
      </div>

      <div class="system-card" :aria-busy="isBusy">
        <div class="system-card__side">
          <span class="system-card__index">01</span>
          <p class="system-card__label">系统连通状态</p>
          <h3>一封来自后端的回执</h3>
          <p>
            <code>GET /api/v1/health</code>
          </p>
        </div>

        <div class="system-card__body">
          <div
            v-if="isBusy"
            class="system-state system-state--loading"
            role="status"
            aria-live="polite"
          >
            <span class="status-mark status-mark--waiting" aria-hidden="true"></span>
            <div>
              <strong>正在叩问服务……</strong>
              <p>请稍候，正在确认后端与数据库的连接。</p>
            </div>
          </div>

          <div
            v-else-if="state === 'ready' && health"
            class="system-state system-state--ready"
            role="status"
            aria-live="polite"
          >
            <div class="system-state__summary">
              <span class="status-mark status-mark--ok" aria-hidden="true"></span>
              <div>
                <strong>系统已就绪</strong>
                <p>后端与数据库均已回应。</p>
              </div>
              <span class="status-pill">运行正常</span>
            </div>
            <dl class="status-grid">
              <div>
                <dt>服务版本</dt>
                <dd>v{{ health.version }}</dd>
              </div>
              <div>
                <dt>数据库</dt>
                <dd>{{ databaseLabel }}</dd>
              </div>
              <div>
                <dt>迁移版本</dt>
                <dd><code>{{ health.database.schema_revision }}</code></dd>
              </div>
              <div>
                <dt>检查时刻（北京时间）</dt>
                <dd>{{ checkedAtText }}</dd>
              </div>
            </dl>
            <button class="text-button" type="button" @click="system.refresh">
              重新检查
              <span aria-hidden="true">↻</span>
            </button>
          </div>

          <div
            v-else
            class="system-state system-state--error"
            role="alert"
          >
            <span class="status-mark status-mark--error" aria-hidden="true"></span>
            <div>
              <strong>暂时没有收到后端的回应</strong>
              <p>{{ errorMessage }}</p>
              <button class="text-button text-button--error" type="button" @click="system.refresh">
                再叩一次门
                <span aria-hidden="true">↻</span>
              </button>
            </div>
          </div>
        </div>
      </div>
    </section>

    <section class="principles" aria-labelledby="principles-heading">
      <div class="principles__intro">
        <p class="eyebrow">我们相信 · WHAT WE KEEP</p>
        <h2 id="principles-heading">不催促，不围观，<br />让记忆按自己的时辰抵达。</h2>
      </div>
      <div class="principles__list">
        <article>
          <span class="principle-number">01</span>
          <h3>时间是诚实的</h3>
          <p>
            写下的时候、数字化的时候、公开的时候，各自被认真记住。
            未知的过去就保持未知，不用猜测把它填满。
          </p>
        </article>
        <article>
          <span class="principle-number">02</span>
          <h3>授权先于展示</h3>
          <p>
            没有获得授权、未经人工校对、尚未通过审核的内容，都不会因为
            “它已经存在于数据库里”而自动出现。
          </p>
        </article>
        <article>
          <span class="principle-number">03</span>
          <h3>安静地等待回应</h3>
          <p>
            这里没有热度排行，也不催促你发言。回声可以沿着关系树继续生长，
            也可以只是一句迟到的、轻轻的回答。
          </p>
        </article>
      </div>
      <RouterLink class="inline-link" to="/roadmap">
        看看这条回声接下来会去往哪里
        <span aria-hidden="true">→</span>
      </RouterLink>
    </section>
  </div>
</template>
