<script setup lang="ts">
import { useAuthStore } from "@/stores/auth";

const auth = useAuthStore();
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
            偶遇一段原声
            <span class="button__arrow" aria-hidden="true">→</span>
          </RouterLink>
          <RouterLink class="button button--paper" to="/origins/new">
            留下我的原声
          </RouterLink>
          <RouterLink class="button button--quiet" to="/capsules">
            我的时间胶囊
            <span class="button__arrow" aria-hidden="true">↗</span>
          </RouterLink>
        </div>

        <div v-if="auth.isAuthenticated && auth.user" class="hero__welcome">
          <p class="hero__welcome-line">
            <span class="tiny-dot" aria-hidden="true"></span>
            欢迎回来，{{ auth.user.display_name }}
          </p>
          <nav class="hero__quick-links" aria-label="我的信笺快捷入口">
            <RouterLink to="/me/origins">我的原声</RouterLink>
            <RouterLink to="/me/echoes">我的回声</RouterLink>
            <RouterLink to="/authorizations">我的授权</RouterLink>
            <RouterLink to="/invitations">我的邀请</RouterLink>
          </nav>
        </div>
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

    <section class="home-concepts" aria-labelledby="concept-heading">
      <div class="section-heading">
        <div>
          <p class="eyebrow">两种声音 · ORIGIN &amp; ECHO</p>
          <h2 id="concept-heading">先有一段文字，才有一封回信。</h2>
        </div>
        <p class="section-heading__note">
          把心里的那段话留在这里，或者慢慢读一读别人留下的文字。
        </p>
      </div>
      <div class="concept-grid">
        <article class="concept-card">
          <span class="concept-card__index" aria-hidden="true">01</span>
          <h3>原声</h3>
          <p>一段曾经被写下、留下或保存的文字。</p>
        </article>
        <article class="concept-card">
          <span class="concept-card__index" aria-hidden="true">02</span>
          <h3>回声</h3>
          <p>在某个时间，对那段文字作出的回应。</p>
        </article>
      </div>
    </section>

    <section class="home-story" aria-labelledby="story-heading">
      <p class="eyebrow">从一本漂流本开始</p>
      <h2 id="story-heading">先把字好好留下，再等一封回信。</h2>
      <p>
        这个项目想从保存一本漂流本里的文字开始：让写下的字被认真留下，也让之后读到它的人，有一个安静回应的地方。
      </p>
      <p class="field-hint">
        关于这段旅程的真实故事和细节，将等项目所有者确认后在这里补充。我们不编造年份、人数或经历。
      </p>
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
            没有获得授权、尚未通过审核的内容，不会因为“它已经存在于系统里”而自动出现。
            你的文字，由你决定给谁看。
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
      <RouterLink class="inline-link" to="/about">
        读一读关于回声
        <span aria-hidden="true">→</span>
      </RouterLink>
    </section>
  </div>
</template>
