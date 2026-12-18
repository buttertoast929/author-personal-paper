<script setup lang="ts">
const phases = [
  {
    number: "00",
    title: "项目初始化",
    state: "done",
    label: "本阶段已完成",
    text: "保留原有项目、建立独立目录与功能分支；补齐中文文档、项目规则、环境模板与安全清单。",
  },
  {
    number: "01",
    title: "最小可运行系统",
    state: "done",
    label: "本阶段已完成",
    text: "FastAPI、SQLite、Alembic 初始迁移、Vue 中文首页与真实健康回执，以及 Windows 安装和启动脚本。",
  },
  {
    number: "02",
    title: "核心业务",
    state: "done",
    label: "本阶段已完成",
    text: "注册登录与安全会话、原声、回声与关系树、三种可见范围、管理员审核、授权确认与撤回、匿名与延迟公开时间胶囊。所有限制都由后端执行，页面连接真实数据库。",
  },
  {
    number: "03",
    title: "完整回声体验",
    state: "done",
    label: "本阶段已完成",
    text: "真实回声池与随机发现、尚无公开回声筛选、历史年份与标签筛选、历史上的今天、近期浏览去重、可配置的六项推荐权重与公开规则说明；不使用外部 AI、向量库或点赞主排序。",
  },
  {
    number: "04",
    title: "漂流本数字档案接入",
    state: "done",
    label: "本阶段已完成",
    text: "北秋漂流本独立档案导入：原脚本最小兼容性修补、manifest 校验与只读预览、正常/失败页隔离、原图/整页/分区受保护关联、OCR 原文与人工校对分开保存、历史日期、授权/审核/校对状态、来源追溯、内容指纹去重与失败记录；真实内容默认私有，不自动进入回声池。",
  },
  {
    number: "05",
    title: "发布准备",
    state: "next",
    label: "下一步",
    text: "全面权限检查、备份恢复演练、Docker 部署、持续集成与适合初学者的完整手册。",
  },
  {
    number: "06",
    title: "AI 辅助",
    state: "planned",
    label: "可选且默认关闭",
    text: "可配置模型适配器、主题建议与语义关联；没有密钥时核心功能照常可用，用户内容不会自动发送给第三方。",
  },
];
</script>

<template>
  <section class="subpage roadmap">
    <div class="subpage__inner">
      <p class="eyebrow">项目蓝图 · ROADMAP</p>
      <h1>让每一段回声，<br />都有迹可循。</h1>
      <p class="subpage__lead">
        我们先把地基铺稳，再一件一件把功能交到你手里。这里如实标出已经完成的内容，
        也老实说明哪些还在路上。
      </p>

      <ol class="phase-list">
        <li
          v-for="item in phases"
          :key="item.number"
          class="phase-item"
          :class="`phase-item--${item.state}`"
        >
          <span class="phase-item__number">{{ item.number }}</span>
          <div class="phase-item__body">
            <div class="phase-item__heading">
              <h2>{{ item.title }}</h2>
              <span class="phase-state">{{ item.label }}</span>
            </div>
            <p>{{ item.text }}</p>
          </div>
        </li>
      </ol>

      <RouterLink class="button button--paper" to="/">
        <span aria-hidden="true">←</span>
        回到首页
      </RouterLink>
    </div>
  </section>
</template>
