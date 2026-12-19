<script setup lang="ts">
// 路径 /roadmap 保留以兼容旧书签；/about 是同一页面的友好别名。
</script>

<template>
  <section class="subpage about-page">
    <div class="subpage__inner">
      <p class="eyebrow">关于回声 · ABOUT</p>
      <h1>让一句话留下，<br />让它在某一天被听见。</h1>
      <p class="subpage__lead">
        回声机制是一个安静保存文字、收藏回应的本地小站。这里没有热度排行，也不替你决定该让谁看见。
      </p>

      <div class="about-concepts">
        <article class="about-card">
          <p class="eyebrow">原声 · ORIGIN</p>
          <h2>原声</h2>
          <p>一段曾经被写下、留下或保存的文字。</p>
        </article>
        <article class="about-card">
          <p class="eyebrow">回声 · ECHO</p>
          <h2>回声</h2>
          <p>在某个时间，对那段文字作出的回应。</p>
        </article>
      </div>

      <section class="about-section" aria-labelledby="about-story-heading">
        <p class="eyebrow">漂流本 · THE FIRST PAGE</p>
        <h2 id="about-story-heading">从一本漂流本开始</h2>
        <p>
          这个项目想从保存一本漂流本里的文字开始：先让字被好好留下，再给读到它的人一个安静回应的地方。
          关于这段旅程的真实故事和细节，将等项目所有者确认后再补充；这里不编造年份、人数或经历。
        </p>
      </section>

      <section class="about-section" aria-labelledby="about-trust-heading">
        <p class="eyebrow">信任 · WHAT YOU CAN EXPECT</p>
        <h2 id="about-trust-heading">你的文字，由你决定给谁看</h2>
        <ul class="about-list">
          <li>新原声默认私有、待审核、未授权。只有你确认公开、审核通过并到约定时间，别人才可能读到。</li>
          <li>你的文字什么时候写下、什么时候可以公开，分开记录；不知道的过去就保持未知。</li>
          <li>指定成员可见的内容，只有你邀请的人登录并主动确认后才会加入；邀请不会授予管理员权限。</li>
          <li>匿名只对普通用户隐藏作者；管理员为审核仍能看到。档案导入则默认私有，不会自动变成公开内容。</li>
          <li>这里没有热度排行、付费推荐或外部 AI 替你打分；读到什么由你的选择和时间的安排共同决定。</li>
        </ul>
      </section>

      <div class="about-actions">
        <RouterLink class="button button--primary" to="/echo-pool">偶遇一段原声</RouterLink>
        <RouterLink class="button button--paper" to="/origins/new">留下我的原声</RouterLink>
      </div>
    </div>
  </section>
</template>
