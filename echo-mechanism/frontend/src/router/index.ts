import { createRouter, createWebHistory, type RouteRecordRaw } from "vue-router";

import HomeView from "@/views/HomeView.vue";

declare module "vue-router" {
  interface RouteMeta {
    title?: string;
    phase?: string;
    lead?: string;
    planned?: string[];
  }
}

export const routes: RouteRecordRaw[] = [
  {
    path: "/",
    name: "home",
    component: HomeView,
    meta: { title: "回声机制" },
  },
  {
    path: "/echo-pool",
    name: "echo-pool",
    component: () => import("@/views/PlannedView.vue"),
    meta: {
      title: "寻找一段回声",
      phase: "阶段 3 · 完整回声体验",
      lead: "回声池会收拢那些已经获得授权、通过审核，并真正抵达公开时间的原声。",
      planned: [
        "随机发现，并避免短时间内反复遇见同一段文字",
        "按年份、主题与“尚未收到回声”筛选",
        "历史上的今天，让旧日的声音与此刻相遇",
      ],
    },
  },
  {
    path: "/origins/new",
    name: "new-origin",
    component: () => import("@/views/PlannedView.vue"),
    meta: {
      title: "留下我的原声",
      phase: "阶段 2 · 核心业务",
      lead: "原声是一段被认真留下的文字。它可以来自此刻，也可以来自一页旧信。",
      planned: [
        "写下正文，并如实记录未知、年份、月份或日期精度",
        "选择私有、指定成员或公开，默认从私有开始",
        "编辑与归档自己的原声，不丢失历史记录",
      ],
    },
  },
  {
    path: "/capsules",
    name: "capsules",
    component: () => import("@/views/PlannedView.vue"),
    meta: {
      title: "我的时间胶囊",
      phase: "阶段 2 · 核心业务",
      lead: "把一段回声托付给未来的某一天。在约定时刻之前，它会安静地留在后端。",
      planned: [
        "按 UTC 保存公开时间，按你的时区展示",
        "未到时间的正文不会出现在页面、接口、搜索或通知中",
        "到达公开时间后，再由后端依据权限放行",
      ],
    },
  },
  {
    path: "/roadmap",
    name: "roadmap",
    component: () => import("@/views/RoadmapView.vue"),
    meta: { title: "项目蓝图" },
  },
  {
    path: "/:pathMatch(.*)*",
    name: "not-found",
    component: () => import("@/views/NotFoundView.vue"),
    meta: { title: "没有找到这一页" },
  },
];

export const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior: () => ({ top: 0 }),
});

router.afterEach((to) => {
  document.title =
    to.name === "home"
      ? "回声机制 · 有些声音，需要很久才能抵达"
      : `${to.meta.title ?? "回声机制"} · 回声机制`;
});
